export const squareRoot = (radicand) => {
  let low = 1;
  let high = radicand;

  while (low <= high) {
    const mid = Math.floor((low + high) / 2);
    const square = mid * mid;

    if (square === radicand) return /* blank 1 */;
    if (square < radicand) low = /* blank 2 */;
    else high = /* blank 3 */;
  }

  return high; // whole-number part for non-perfect squares
};