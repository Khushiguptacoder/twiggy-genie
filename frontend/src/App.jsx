import { useCallback, useEffect, useState } from "react";
import "./App.css";

const API_URL = (
  import.meta.env.VITE_API_URL ??
  (import.meta.env.PROD ? "" : "http://127.0.0.1:8000")
).replace(/\/+$/, "");
const CHAT_HISTORY_KEY = "twiggy_chat_history";
const INITIAL_MESSAGES = [
  {
    sender: "bot",
    text: "Hey! 👋 Welcome to Twiggy Genie. What would you like to eat today?",
  },
];

function App() {
  const [message, setMessage] = useState("");
  const [token, setToken] = useState(() => localStorage.getItem("twiggy_token") || "");
  const [loading, setLoading] = useState(false);
  const [authMode, setAuthMode] = useState("login");
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");
  const [authForm, setAuthForm] = useState({
    name: "",
    email: "",
    password: "",
    address: "",
    diet: "veg",
    allergens: "",
    budget: "500",
  });
  const [messages, setMessages] = useState(() => {
    try {
      const savedMessages = localStorage.getItem(CHAT_HISTORY_KEY);
      if (!savedMessages) return INITIAL_MESSAGES;

      const parsedMessages = JSON.parse(savedMessages);
      return Array.isArray(parsedMessages) ? parsedMessages : INITIAL_MESSAGES;
    } catch (error) {
      console.error("Unable to restore chat history:", error);
      return INITIAL_MESSAGES;
    }
  });

  const [cart, setCart] = useState([]);
  const [cartTotal, setCartTotal] = useState(0);
  const [isCartOpen, setIsCartOpen] = useState(false);
  const [preview, setPreview] = useState(null);
  const [orderId, setOrderId] = useState("");
  const [orderStatus, setOrderStatus] = useState("");
  const [confirmAbove2000, setConfirmAbove2000] = useState(false);

  useEffect(() => {
    try {
      localStorage.setItem(CHAT_HISTORY_KEY, JSON.stringify(messages));
    } catch (error) {
      console.error("Unable to persist chat history:", error);
    }
  }, [messages]);

  const fetchCart = useCallback(async (activeToken = token) => {
    if (!activeToken) return;

    try {
      const response = await fetch(`${API_URL}/api/cart/view`, {
        headers: {
          Authorization: `Bearer ${activeToken}`,
        },
      });

      if (!response.ok) {
        throw new Error("Unable to fetch cart");
      }

      const data = await response.json();
      setCart(data.items || []);
      setCartTotal(data.total_price || 0);
    } catch (error) {
      console.error("Cart Error:", error);
    }
  }, [token]);

  useEffect(() => {
    if (token) fetchCart(token);
  }, [fetchCart, token]);

  const handleAuthSubmit = async (event) => {
    event.preventDefault();
    setAuthError("");
    setAuthLoading(true);

    try {
      if (authMode === "signup") {
        const signupResponse = await fetch(`${API_URL}/api/auth/signup`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: authForm.name,
            email: authForm.email,
            password: authForm.password,
            address: authForm.address || null,
            diet: authForm.diet,
            allergens: authForm.allergens
              .split(",")
              .map((allergen) => allergen.trim())
              .filter(Boolean),
            budget: Number(authForm.budget),
          }),
        });
        const signupData = await signupResponse.json();
        if (!signupResponse.ok) {
          throw new Error(signupData.detail || "Unable to create your account");
        }
      }

      const loginResponse = await fetch(`${API_URL}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({
          username: authForm.email,
          password: authForm.password,
        }),
      });
      const loginData = await loginResponse.json();
      if (!loginResponse.ok) {
        throw new Error(loginData.detail || "Unable to sign in");
      }

      localStorage.setItem("twiggy_token", loginData.access_token);
      setToken(loginData.access_token);
      setAuthForm((form) => ({ ...form, password: "" }));
    } catch (error) {
      setAuthError(error.message);
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("twiggy_token");
    localStorage.removeItem(CHAT_HISTORY_KEY);
    setToken("");
    setMessages(INITIAL_MESSAGES);
    setCart([]);
    setCartTotal(0);
    setPreview(null);
    setOrderId("");
    setOrderStatus("");
  };

  const previewOrder = async () => {
    try {
      const response = await fetch(`${API_URL}/api/orders/preview`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to preview order");
      setPreview(data);
      setOrderId(String(data.order_id));
      setOrderStatus(data.status);
      setConfirmAbove2000(false);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: `Order preview error: ${error.message}` },
      ]);
    }
  };

  const placeOrder = async () => {
    if (!preview?.confirmation_id) return;

    const confirmed = preview.requires_extra_confirmation
      ? confirmAbove2000
      : window.confirm("Place this order?");

    if (!confirmed) return;

    try {
      const consentResponse = await fetch(`${API_URL}/api/orders/confirm`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          confirm_above_2000: confirmAbove2000,
        }),
      });
      const consentData = await consentResponse.json();
      if (!consentResponse.ok) {
        throw new Error(consentData.detail || "Unable to record order confirmation");
      }

      const response = await fetch(`${API_URL}/api/orders/place`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          consent_token: consentData.consent_token,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to place order");
      setOrderId(String(data.order_id));
      setOrderStatus(data.status);
      setPreview(null);
      await fetchCart();
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: `Order placement error: ${error.message}` },
      ]);
    }
  };

  const trackOrder = async () => {
    if (!orderId) return;
    try {
      const response = await fetch(`${API_URL}/api/orders/track/${orderId}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to track order");
      setOrderStatus(data.status);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: `Order tracking error: ${error.message}` },
      ]);
    }
  };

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
      await fetchCart();
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        { sender: "bot", text: `Error: ${error.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  if (!token) {
    return (
      <main className="auth-page">
        <section className="auth-card" aria-labelledby="auth-title">
          <div className="logo"><span>🍃</span> Twiggy Genie</div>
          <h1 id="auth-title">
            {authMode === "signup" ? "Create your account" : "Welcome back"}
          </h1>
          <p>Sign in to search restaurants and manage your orders.</p>

          <form className="auth-form" onSubmit={handleAuthSubmit}>
            {authMode === "signup" && (
              <>
                <label>
                  Name
                  <input
                    autoComplete="name"
                    required
                    value={authForm.name}
                    onChange={(event) =>
                      setAuthForm((form) => ({ ...form, name: event.target.value }))
                    }
                  />
                </label>
                <label>
                  Address (optional)
                  <input
                    autoComplete="street-address"
                    value={authForm.address}
                    onChange={(event) =>
                      setAuthForm((form) => ({ ...form, address: event.target.value }))
                    }
                  />
                </label>
                <label>
                  Dietary preference
                  <select
                    value={authForm.diet}
                    onChange={(event) =>
                      setAuthForm((form) => ({ ...form, diet: event.target.value }))
                    }
                  >
                    <option value="veg">Vegetarian</option>
                    <option value="jain">Jain</option>
                    <option value="eggetarian">Eggetarian</option>
                    <option value="nonveg">Non-vegetarian</option>
                  </select>
                </label>
                <label>
                  Allergens (comma-separated)
                  <input
                    placeholder="e.g. peanuts, dairy"
                    value={authForm.allergens}
                    onChange={(event) =>
                      setAuthForm((form) => ({
                        ...form,
                        allergens: event.target.value,
                      }))
                    }
                  />
                </label>
                <label>
                  Order budget (₹)
                  <input
                    type="number"
                    min="1"
                    step="0.01"
                    required
                    value={authForm.budget}
                    onChange={(event) =>
                      setAuthForm((form) => ({ ...form, budget: event.target.value }))
                    }
                  />
                </label>
              </>
            )}

            <label>
              Email
              <input
                type="email"
                autoComplete="email"
                required
                value={authForm.email}
                onChange={(event) =>
                  setAuthForm((form) => ({ ...form, email: event.target.value }))
                }
              />
            </label>
            <label>
              Password
              <input
                type="password"
                autoComplete={authMode === "signup" ? "new-password" : "current-password"}
                minLength={authMode === "signup" ? 8 : undefined}
                required
                value={authForm.password}
                onChange={(event) =>
                  setAuthForm((form) => ({ ...form, password: event.target.value }))
                }
              />
            </label>

            {authError && <p className="auth-error" role="alert">{authError}</p>}

            <button className="auth-submit" type="submit" disabled={authLoading}>
              {authLoading
                ? "Please wait..."
                : authMode === "signup"
                  ? "Create account"
                  : "Sign in"}
            </button>
          </form>

          <button
            className="auth-mode-toggle"
            type="button"
            onClick={() => {
              setAuthError("");
              setAuthMode((mode) => (mode === "signup" ? "login" : "signup"));
            }}
          >
            {authMode === "signup"
              ? "Already have an account? Sign in"
              : "New to Twiggy Genie? Create an account"}
          </button>
        </section>
      </main>
    );
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="logo"><span>🍃</span> Twiggy Genie</div>
        <button className="new-chat" onClick={() => setMessages(INITIAL_MESSAGES)}>＋ New Chat</button>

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
          <button className="sign-out" type="button" onClick={handleLogout}>
            Sign out
          </button>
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

            <aside className={`cart-panel${isCartOpen ? " is-open" : ""}`}>
        <div className="cart-header">
          <h2>🛒 Your Cart</h2>
          <span>{cart.reduce((sum, item) => sum + item.quantity, 0)} items</span>
          <button
            className="cart-collapse-toggle"
            type="button"
            aria-expanded={isCartOpen}
            aria-controls="cart-content"
            onClick={() => setIsCartOpen((open) => !open)}
          >
            {isCartOpen ? "Hide cart" : "View cart"}
          </button>
        </div>

        <div className="cart-content" id="cart-content">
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

            <button
              className="cart-action"
              type="button"
              onClick={previewOrder}
              disabled={!token}
            >
              Preview Order
            </button>
          </div>
        )}

        {preview && (
          <div className="order-preview">
            <strong>Order Preview</strong>
            <p>Items: {preview.items?.length || 0}</p>
            <p>Total: ₹{preview.total_price}</p>

            {preview.requires_extra_confirmation && (
              <label className="order-confirmation">
                <input
                  type="checkbox"
                  checked={confirmAbove2000}
                  onChange={(event) => setConfirmAbove2000(event.target.checked)}
                />
                Confirm order above ₹2000
              </label>
            )}

            <button
              className="cart-action place-order"
              type="button"
              onClick={placeOrder}
              disabled={preview.requires_extra_confirmation && !confirmAbove2000}
            >
              Place Order
            </button>
          </div>
        )}

        {orderStatus && (
          <div className="order-tracking">
            <strong>Order #{orderId}</strong>
            <p>Status: {orderStatus}</p>
            <button className="cart-action" type="button" onClick={trackOrder}>
              Refresh Tracking
            </button>
          </div>
        )}

        <div className="cart-footer">
          <div className="secure-text">🔒 Secure ordering experience</div>
          <p>Powered by Twiggy Genie AI</p>
        </div>
        </div>
      </aside>
    </div>
  );
}

export default App;