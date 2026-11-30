// Returns the ordinal suffix ("st", "nd", "rd", or "th") for a given number.
//
// English ordinal rules:
//   - Numbers whose last two digits are 11, 12, or 13 always use "th"
//     (the "teens exception": 11th, 12th, 13th — not 11st/12nd/13rd).
//     This check must come first so it overrides the last-digit rules below.
//   - Otherwise, numbers ending in 1 → "st"  (1st, 21st, 101st, …)
//   - Numbers ending in 2 → "nd"              (2nd, 22nd, 52nd, …)
//   - Numbers ending in 3 → "rd"              (3rd, 33rd, 123rd, …)
//   - All other numbers   → "th"              (4th, 10th, 100th, …)
const getSuffix = (number) => {
  const lastTwoDigits = number % 100; // used to detect the 11–13 teens exception
  const lastDigit = number % 10;      // used for the standard 1/2/3 rules

  // Teens exception: 11, 12, 13 (and 111, 112, 113, etc.) → "th"
  if (lastTwoDigits >= 11 && lastTwoDigits <= 13) {
    return 'th';
  }

  if (lastDigit === 1) {
    return 'st';
  }

  if (lastDigit === 2) {
    return 'nd';
  }

  if (lastDigit === 3) {
    return 'rd';
  }

  return 'th';
};

export const format = (name, number) =>
  `${name}, you are the ${number}${getSuffix(number)} customer we serve today. Thank you!`;
