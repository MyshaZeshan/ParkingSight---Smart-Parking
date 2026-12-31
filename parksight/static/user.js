// A random code for this browser tab, so the server knows whose reservation it is.
let me = sessionStorage.getItem("user");
if (!me) {
  me = [...crypto.getRandomValues(new Uint8Array(16))].map(n => n.toString(16).padStart(2, "0")).join("");
  sessionStorage.setItem("user", me);
}
const ask = (url, options = {}) => fetch(url, { ...options, headers: { "X-User": me, "Content-Type": "application/json" } });
const TRIP = 15000;  // how long the arrow takes to reach a reserved slot, in ms
const heldText = mine => {
  if (mine.parked) return `You are parked in slot ${mine.slot}. This is simulated: the arrow arrived, not a real car.`;
  const left = Math.ceil(mine.left / 60);
  return `Slot ${mine.slot} is reserved for you for ${left > 1 ? `${left} more minutes` : "less than 1 more minute"}. Only people who use this app can see this.`;
};
