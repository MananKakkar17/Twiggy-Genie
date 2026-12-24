import { useState } from "react";
import { inr } from "../../lib/money.js";
import { useShop } from "../../state/ShopContext.jsx";
import Dialog from "../Dialog.jsx";
import Icon from "../Icon.jsx";
import SidePanel from "../shop/SidePanel.jsx";

export default function Workspace({ children }) {
  const { cart } = useShop();
  const [sheet, setSheet] = useState(false);
  return (
    <div className="workspace">
      <div className="workspace-main">
        <button type="button" className="cart-bar" onClick={() => setSheet(true)}>
          <Icon name="cart" size={18} />
          <span className="cart-bar-text">
            Cart
            {cart.item_count ? `, ${cart.item_count} ${cart.item_count === 1 ? "item" : "items"}, ${inr(cart.total)}` : ", empty"}
          </span>
          <span className="cart-bar-go">
            View
            <Icon name="arrow" size={15} />
          </span>
        </button>
        {children}
      </div>
      <aside className="workspace-aside" aria-label="Cart and live order">
        <SidePanel />
      </aside>
      <Dialog open={sheet} onClose={() => setSheet(false)} title="Cart and live order" labelledBy="sheet-title" wide>
        <SidePanel />
      </Dialog>
    </div>
  );
}
