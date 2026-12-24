import { useShop } from "../../state/ShopContext.jsx";
import { pickLiveOrder } from "../../lib/orderStages.js";
import CartPanel from "./CartPanel.jsx";
import OrderTracker from "./OrderTracker.jsx";

export default function SidePanel() {
  const { orders } = useShop();
  const order = pickLiveOrder(orders);
  return (
    <div className="side-panel">
      <CartPanel />
      <OrderTracker order={order} compact={false} />
    </div>
  );
}
