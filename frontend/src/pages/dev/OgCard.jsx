import "../../styles/og.css";
import DishImage from "../../components/DishImage.jsx";
import Icon from "../../components/Icon.jsx";
import Logo from "../../components/Logo.jsx";
import VegMark from "../../components/VegMark.jsx";

export default function OgCard() {
  return (
    <div className="og">
      <div className="og-copy">
        <Logo size={56} />
        <h1>
          <b>Order food by</b> <span className="serif">just asking</span>
        </h1>
        <p>Genie checks your diet, allergens and budget, then orders only after you say yes.</p>
      </div>
      <div className="og-art">
        <div className="og-disc" />
        <DishImage name="Gulab Jamun" className="og-peek og-peek-a" eager />
        <DishImage name="Mysore Masala Dosa" className="og-peek og-peek-b" eager />
        <DishImage name="Paneer Butter Masala" className="og-photo" eager />
        <div className="og-card">
          <p className="og-card-name">
            <VegMark type="veg" />
            Paneer Butter Masala
          </p>
          <p className="og-card-foot">
            <b>₹409</b>
            <span>
              <Icon name="star" size={14} /> 4.7
            </span>
          </p>
        </div>
      </div>
    </div>
  );
}
