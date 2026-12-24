import { inr } from "../../lib/money.js";
import { useShop } from "../../state/ShopContext.jsx";
import Dialog from "../Dialog.jsx";

export default function ReplaceCartDialog() {
  const { replaceAsk, cart, confirmReplace, cancelReplace } = useShop();
  return (
    <Dialog open={Boolean(replaceAsk)} onClose={cancelReplace} title="Start a new cart?" labelledBy="replace-title">
      <p className="muted">
        Your cart already has {cart.item_count} {cart.item_count === 1 ? "item" : "items"} from{" "}
        <b>{cart.restaurant?.name}</b> ({inr(cart.total)}). A cart holds one restaurant, so adding{" "}
        <b>{replaceAsk?.dish.name}</b> means starting over.
      </p>
      <div className="dialog-actions">
        <button type="button" className="btn btn-quiet" onClick={cancelReplace}>
          Keep my cart
        </button>
        <button type="button" className="btn" onClick={confirmReplace}>
          Start a new cart
        </button>
      </div>
    </Dialog>
  );
}
