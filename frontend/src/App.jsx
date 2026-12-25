import { useEffect, useState } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";

function App() {
  const [message, setMessage] = useState("");
  const [token, setToken] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([
    {
      sender: "bot",
      text: "Hey! 👋 Welcome to Twiggy Genie. What would you like to eat today?",
    },
  ]);

  const [cart, setCart] = useState([]);
  const [cartTotal, setCartTotal] = useState(0);

  useEffect(() => {
    const createToken = async () => {
      try {
        const response = await fetch(`${API_URL}/api/eval/token`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            diet: "veg",
            allergens: [],
            city: "Delhi",
            budget: 500,
          }),
        });

        if (!response.ok) throw new Error("Authentication failed");

        const data = await response.json();
        setToken(data.token);
      } catch (error) {
        console.error(error);
        setMessages((prev) => [
          ...prev,
          { sender: "bot", text: "Unable to connect to the backend. Please try again." },
        ]);
        await fetchCart();
      }
    };

    createToken();
  }, []);
  const fetchCart = async () => {
  if (!token) return;

  try {
    const response = await fetch(`${API_URL}/api/cart/view`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      throw new Error("Unable to fetch cart");
    }

    const data = await response.json();
    console.log("CART API RESPONSE:", data);

    setCart(data.items || []);
    setCartTotal(data.total_price || 0);

  } catch (error) {
    console.error("Cart Error:", error);
  }
};
useEffect(() => {
  if (token) {
    fetchCart();
  }
}, [token]);

  const handleSend = async () => {
    if (!message.trim() || loading) return;

    const userMessage = message;
    setMessage("");

    setMessages((prev) => [
      ...prev,
      { sender: "user", text: userMessage },
    ]);

    if (!token) {
      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: "Please wait, connecting to Twiggy Genie..." },
      ]);
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/api/chat/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message: userMessage }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Something went wrong");
      }

      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: data.response },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: `Error: ${error.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="logo"><span>🍃</span> Twiggy Genie</div>
        <button className="new-chat" onClick={() => setMessages([
          { sender: "bot", text: "Hey! 👋 What would you like to eat today?" }
        ])}>＋ New Chat</button>

        <div className="side-heading">MENU</div>
        <div className="side-item">💬 AI Assistant</div>
        <div className="side-item">🍽️ Restaurants</div>
        <div className="side-item">📦 My Orders</div>
        <div className="side-item">❤️ Favorites</div>

        <div className="sidebar-bottom">
          <div className="profile-avatar">K</div>
          <div><strong>Khushi</strong><small>Food Explorer</small></div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <h2>AI Food Assistant</h2>
            <p>Order smarter. Eat happier.</p>
          </div>
          <div className="status">
            <span></span> {token ? "AI Assistant Online" : "Connecting..."}
          </div>
        </header>

        <section className="welcome">
          <div className="welcome-icon">🍃</div>
          <h1>Your cravings, <span>our command.</span></h1>
          <p>Discover restaurants, explore menus and order your favourite meals with AI.</p>
        </section>

        <section className="chat-area">
          <div className="chat-title">
            <h3>💬 Chat with Twiggy</h3>
            <span>AI Powered</span>
          </div>

          <div className="messages">
            {messages.map((item, index) => (
              <div key={index} className={`message-row ${item.sender}`}>
                {item.sender === "bot" && <div className="bot-avatar">🍃</div>}
                <div className="message-bubble">{item.text}</div>
              </div>
            ))}

            {loading && (
              <div className="message-row bot">
                <div className="bot-avatar">🍃</div>
                <div className="message-bubble">Twiggy is thinking... ⏳</div>
              </div>
            )}
          </div>

          <div className="suggestions">
            {[
              "Find pizza restaurants 🍕",
              "Show vegetarian food 🥗",
              "Find food under ₹300 💰",
            ].map((item) => (
              <button key={item} onClick={() => setMessage(item)}>
                {item}
              </button>
            ))}
          </div>

          <div className="input-area">
            <input
              type="text"
              placeholder="Tell Twiggy what you want to eat..."
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSend()}
            />
            <button onClick={handleSend} disabled={loading}>➤</button>
          </div>
        </section>
      </main>

            <aside className="cart-panel">
        <div className="cart-header">
          <h2>🛒 Your Cart</h2>
          <span>{cart.reduce((sum, item) => sum + item.quantity, 0)} items</span>
        </div>

        {cart.length === 0 ? (
          <div className="empty-cart">
            <div>🛍️</div>
            <h3>Your cart is empty</h3>
            <p>Delicious food is just a conversation away!</p>
          </div>
        ) : (
          <div className="cart-items">
            {cart.map((item, index) => (
              <div className="cart-item" key={index}>
                <div>
                  <strong>{item.dish_name}</strong>
                  <p>Quantity: {item.quantity}</p>
                  <small>₹{item.price} × {item.quantity}</small>
                </div>
                <strong>₹{item.subtotal}</strong>
              </div>
            ))}

            <div className="cart-total">
              <strong>Total Amount</strong>
              <strong>₹{cartTotal}</strong>
            </div>
          </div>
        )}

        <div className="cart-footer">
          <div className="secure-text">🔒 Secure ordering experience</div>
          <p>Powered by Twiggy Genie AI</p>
        </div>
      </aside>
    </div>
  );
}

export default App;