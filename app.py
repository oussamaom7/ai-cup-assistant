import streamlit as st
import requests

API_URL = "http://localhost:8001/chat"

st.set_page_config(
    page_title="Printshop Commerce Agent",
    page_icon="🛒",
    layout="wide",
)

INTENT_LABELS = {
    "event_planning": "🎉 Event Planning",
    "product_question": "📦 Product Question",
    "pricing": "💰 Pricing",
    "delivery": "🚚 Delivery",
    "purchase": "🛒 Purchase",
    "general": "💬 General",
}

# ---------------------------------------------------------------------------
# Session state init
# ---------------------------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []
if "cart" not in st.session_state:
    st.session_state.cart = []
if "products" not in st.session_state:
    try:
        r = requests.get("http://localhost:8001/products", timeout=5)
        st.session_state.products = {
            v["id"]: {
                "product_name": p["name"],
                "size": v["title"],
                "price": v["price_per_unit"],
            }
            for p in r.json()
            for v in p["variants"]
        }
    except Exception:
        st.session_state.products = {}

# ---------------------------------------------------------------------------
# Helper: render a structured agent response
# ---------------------------------------------------------------------------
def render_response(data: dict, show_cart_btn: bool = True):
    intent_key = data.get("intent", "general")
    badges = INTENT_LABELS.get(intent_key, "💬 General")
    if data.get("memory_used"):
        badges += "  · 🧠 memory"
    st.markdown(f"**{badges}**")

    if data.get("summary"):
        st.caption(f"_{data['summary']}_")

    st.markdown(data.get("response", ""))

    # Recommendation card
    rec = data.get("recommendation") or {}
    if rec and (rec.get("product_name") or rec.get("quantity")):
        with st.container(border=True):
            st.markdown("#### 📦 Recommended Product")
            c1, c2, c3 = st.columns(3)
            if rec.get("product_name"):
                c1.markdown(f"**{rec['product_name']}**")
            if rec.get("cup_size") and rec["cup_size"] != "unknown":
                c2.metric("Size", rec["cup_size"])
            if rec.get("quantity"):
                c3.metric("Quantity", f"{rec['quantity']} units")
            if rec.get("unit_price") and rec.get("quantity"):
                est = rec["unit_price"] * rec["quantity"]
                st.caption(
                    f"€{rec['unit_price']:.2f}/unit · Estimated total: **€{est:.2f}**"
                )
            if rec.get("reason"):
                st.caption(f"Why: {rec['reason']}")

    if data.get("design_idea"):
        st.info(f"💡 **Design idea:** {data['design_idea']}")

    if data.get("cta"):
        st.success(f"👉 {data['cta']}")

    # Cart action button
    cart_action = data.get("cart_action") or {}
    vid = cart_action.get("product_variant_id")
    if show_cart_btn and cart_action.get("action") == "add_to_cart" and vid:
        qty = int(cart_action.get("quantity") or 1)
        meta = st.session_state.products.get(vid, {})
        btn_label = (
            f"🛒 Add {qty}× {meta.get('product_name', vid)} "
            f"({meta.get('size', '?')}) to cart"
        )
        if st.button(btn_label, key=f"cart_{vid}_{qty}_{hash(data.get('response',''))}"):
            for item in st.session_state.cart:
                if item["product_variant_id"] == vid:
                    item["quantity"] += qty
                    break
            else:
                st.session_state.cart.append({"product_variant_id": vid, "quantity": qty})
            st.success(f"Added {qty} units to your cart!")
            st.rerun()


# ---------------------------------------------------------------------------
# Layout: chat (left) + cart panel (right)
# ---------------------------------------------------------------------------
chat_col, cart_col = st.columns([3, 1])

# ── CART PANEL ──────────────────────────────────────────────────────────
with cart_col:
    st.subheader("🛒 Cart")
    if not st.session_state.cart:
        st.caption("Your cart is empty.")
    else:
        total_units = 0
        total_price = 0.0
        for item in st.session_state.cart:
            vid = item["product_variant_id"]
            qty = item["quantity"]
            meta = st.session_state.products.get(vid, {})
            name = meta.get("product_name", vid)
            size = meta.get("size", "?")
            price = meta.get("price", 0.0)
            subtotal = price * qty
            total_units += qty
            total_price += subtotal
            st.markdown(f"**{name}** ({size})")
            st.caption(f"{qty} × €{price:.2f} = **€{subtotal:.2f}**")
            st.divider()
        st.metric("Total units", total_units)
        st.metric("Estimated total", f"€{total_price:.2f}")
        if st.button("🗑️ Clear cart", use_container_width=True):
            st.session_state.cart = []
            st.rerun()

# ── CHAT PANEL ──────────────────────────────────────────────────────────
with chat_col:
    st.title("🛒 Printshop Commerce Agent")
    st.caption("Powered by Llama3 · RAG · Full memory · Cart actions")

    if not st.session_state.messages:
        with st.chat_message("assistant"):
            st.markdown(
                "Hello! I'm your **Printshop Commerce Agent**. "
                "Tell me about your event or what you need — I'll recommend the right product, "
                "calculate your quantity, and add it straight to your cart."
            )

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant" and msg.get("data"):
                render_response(msg["data"], show_cart_btn=False)
            else:
                st.markdown(msg["content"])

    if prompt := st.chat_input("Describe your event, ask about products, or say 'add to cart'..."):
        st.session_state.messages.append({"role": "user", "content": prompt, "data": None})
        with st.chat_message("user"):
            st.markdown(prompt)

        history_payload = [
            {
                "role": m["role"],
                "content": (
                    m["data"].get("response", "") if m.get("data") else m.get("content", "")
                ),
            }
            for m in st.session_state.messages[:-1]
        ]

        with st.chat_message("assistant"):
            with st.spinner("Analyzing your request..."):
                try:
                    resp = requests.post(
                        API_URL,
                        json={"message": prompt, "history": history_payload},
                        timeout=90,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    error_msg = None
                except requests.exceptions.ConnectionError:
                    data = None
                    error_msg = "Cannot connect to backend. Run: `uvicorn main:app --reload --port 8001`"
                except Exception as e:
                    data = None
                    error_msg = f"Error: {e}"

            if data:
                render_response(data, show_cart_btn=True)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": data.get("response", ""),
                    "data": data,
                })
            else:
                st.error(error_msg)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": error_msg,
                    "data": None,
                })

    # Sidebar with examples
    with st.sidebar:
        st.header("Example prompts")
        examples = [
            "I have a wedding for 120 guests",
            "Best cup for a beer festival?",
            "I need eco-friendly cups for 300 people",
            "How much for 1000 full-color cups?",
            "I want to order the cups you recommended",
            "How long is delivery?",
        ]
        for ex in examples:
            st.write(f"• {ex}")
        st.divider()
        if st.button("🗑️ Clear conversation"):
            st.session_state.messages = []
            st.rerun()
