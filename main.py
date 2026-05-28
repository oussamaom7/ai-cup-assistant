from typing import Optional
from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session, joinedload
from pydantic import BaseModel
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage
from rag import load_vector_db
from db import Base, SessionLocal, engine
from models import Product

app = FastAPI(title="Printshop Commerce Agent", version="3.0.0")

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def load_products(db: Session) -> list[dict]:
    products = (
        db.query(Product)
        .options(joinedload(Product.variants))
        .order_by(Product.name.asc())
        .all()
    )

    result = []
    for p in products:
        result.append(
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "material": p.material,
                "use_case": p.use_case,
                "variants": [
                    {
                        "id": v.id,
                        "title": v.title,
                        "price_per_unit": v.price_per_unit,
                        "min_qty": v.min_qty,
                    }
                    for v in p.variants
                ],
            }
        )

    return result


def format_products(products: list[dict]) -> str:
    lines = []
    for p in products:
        lines.append(f"\nProduct: {p['name']} (ID: {p['id']})")
        lines.append(f"  Use case: {p['use_case']}")
        for v in p["variants"]:
            lines.append(
                f"  - Variant: {v['title']} | variant_id: {v['id']} "
                f"| €{v['price_per_unit']:.2f}/unit | min. {v['min_qty']} units"
            )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Prompt template (plain string — filled manually so we can inject history)
# ---------------------------------------------------------------------------
PROMPT_TEMPLATE = """\
You are an AI Commerce Agent for an e-commerce store selling personalized reusable cups.

Your role is not just to chat.
Your role is to act as a SALES ENGINE + PRODUCT RECOMMENDATION + ORDER ASSISTANT.

You help users:
- choose the right product
- decide quantity based on events
- understand pricing and delivery
- complete purchases by adding items to cart

---

# CORE BEHAVIOR
1. Understand user intent (event, purchase, pricing, delivery, general question)
2. Use memory from the conversation when relevant
3. Recommend real products from the catalog below ONLY
4. If purchase intent is detected, prepare a cart_action
5. Be concise, practical, and conversion-focused

---

# INTENT TYPES
- event_planning → weddings, birthdays, corporate events
- product_question → asking about cup type, size, usage
- pricing → cost, budget, quantity optimization
- delivery → shipping time, logistics
- purchase → user wants to buy or add to cart
- general → anything else

---

# DECISION RULES
- If user mentions number of guests → compute quantity × 1.2 (buffer)
- Wedding → prefer Premium PP Cup, elegant design, 33cl
- Beer / festival → prefer Festival Reusable Cup, 33cl
- Eco / sustainable → prefer Eco PLA Cup
- Coffee / hot drinks → prefer Cardboard Hot Cup
- Cocktails / transparent → prefer Clear PET Cup
- If missing key data → ask ONE precise question only
- If purchase intent → ALWAYS populate cart_action

---

# AVAILABLE PRODUCTS (use ONLY these):
{products}

---

# STORE KNOWLEDGE (RAG context):
{context}

---

# CONVERSATION HISTORY (use this as memory):
{history}

---

# USER MESSAGE:
{question}

---

# OUTPUT — STRICT JSON ONLY (no markdown, no explanation outside JSON):
{{
  "intent": "event_planning | product_question | pricing | delivery | purchase | general",
  "memory_used": true or false,
  "summary": "short reasoning of user intent",
  "recommendation": {{
    "product_name": "<name from catalog or null>",
    "product_id": "<product id from catalog or null>",
    "cup_size": "20cl | 25cl | 33cl | 50cl | unknown",
    "variant_id": "<variant_id from catalog or null>",
    "quantity": <number or null>,
    "unit_price": <number or null>,
    "reason": "<short explanation>"
  }},
  "cart_action": {{
    "action": "add_to_cart or null",
    "product_variant_id": "<variant_id or null>",
    "quantity": <number or null>
  }},
  "response": "<natural language response to the user>",
  "cta": "<call to action or null>"
}}"""

# ---------------------------------------------------------------------------
# LLM and vector DB
# ---------------------------------------------------------------------------
try:
    db = load_vector_db()
    llm = ChatOllama(model="llama3", temperature=0.3, format="json")
except Exception as e:
    raise RuntimeError(f"Failed to initialize agent: {e}") from e

retriever = db.as_retriever(search_kwargs={"k": 5})


def format_history(history: list[dict]) -> str:
    if not history:
        return "No previous conversation."
    lines = []
    for msg in history[-8:]:  # keep last 4 exchanges (8 messages)
        role = "Customer" if msg["role"] == "user" else "Assistant"
        content = msg.get("content") or msg.get("response", "")
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def parse_llm_output(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"response": raw, "intent": "general", "memory_used": False,
                "summary": "", "recommendation": None,
                "cart_action": {"action": None, "product_variant_id": None, "quantity": None},
                "cta": None}

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class HistoryMessage(BaseModel):
    role: str        # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[HistoryMessage] = []


class Recommendation(BaseModel):
    product_name: Optional[str] = None
    product_id: Optional[str] = None
    cup_size: Optional[str] = None
    variant_id: Optional[str] = None
    quantity: Optional[int] = None
    unit_price: Optional[float] = None
    reason: Optional[str] = None


class CartAction(BaseModel):
    action: Optional[str] = None
    product_variant_id: Optional[str] = None
    quantity: Optional[int] = None


class ChatResponse(BaseModel):
    intent: Optional[str] = None
    memory_used: bool = False
    summary: Optional[str] = None
    recommendation: Optional[Recommendation] = None
    cart_action: CartAction = CartAction()
    response: str
    cta: Optional[str] = None

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
@app.get("/{locale}/health")
async def health(locale: str = "en", db: Session = Depends(get_db)):
    product_count = db.query(Product).count()
    return {"status": "ok", "model": "llama3", "products": product_count, "locale": locale}


@app.get("/products")
@app.get("/{locale}/products")
async def list_products(locale: str = "en", db: Session = Depends(get_db)):
    return load_products(db)


@app.get("/store")
@app.get("/{locale}/store")
async def store(locale: str = "en", db: Session = Depends(get_db)):
    """Human-readable store catalog grouped by product with variant details."""
    catalog = []
    for p in load_products(db):
        catalog.append({
            "id": p["id"],
            "name": p["name"],
            "description": p["description"],
            "material": p["material"],
            "use_case": p["use_case"],
            "variants": [
                {
                    "variant_id": v["id"],
                    "size": v["title"],
                    "price": f"€{v['price_per_unit']:.2f}/unit",
                    "min_order": v["min_qty"],
                }
                for v in p["variants"]
            ],
        })
    return {
        "locale": locale,
        "total_products": len(catalog),
        "products": catalog,
    }


async def _handle_chat(req: ChatRequest, db: Session) -> ChatResponse:
    """Core chat logic shared by all route variants."""
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    products = load_products(db)
    if not products:
        raise HTTPException(status_code=500, detail="No products found in database.")

    docs = retriever.invoke(req.message)
    context = "\n\n".join(d.page_content for d in docs)

    history_str = format_history([m.model_dump() for m in req.history])
    memory_available = len(req.history) > 0

    full_prompt = PROMPT_TEMPLATE.format(
        products=format_products(products),
        context=context,
        history=history_str,
        question=req.message,
    )

    raw_output = llm.invoke([HumanMessage(content=full_prompt)]).content
    parsed = parse_llm_output(raw_output)

    rec_data = parsed.get("recommendation") or {}
    recommendation = Recommendation(**{
        k: rec_data.get(k) for k in Recommendation.model_fields
    }) if rec_data else None

    ca_data = parsed.get("cart_action") or {}
    cart_action = CartAction(
        action=ca_data.get("action"),
        product_variant_id=ca_data.get("product_variant_id"),
        quantity=ca_data.get("quantity"),
    )

    return ChatResponse(
        intent=parsed.get("intent"),
        memory_used=bool(parsed.get("memory_used", memory_available and bool(rec_data))),
        summary=parsed.get("summary"),
        recommendation=recommendation,
        cart_action=cart_action,
        response=parsed.get("response", raw_output),
        cta=parsed.get("cta"),
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, db: Session = Depends(get_db)):
    return await _handle_chat(req, db)


@app.post("/{locale}/chat", response_model=ChatResponse)
async def chat_locale(locale: str, req: ChatRequest, db: Session = Depends(get_db)):
    return await _handle_chat(req, db)
