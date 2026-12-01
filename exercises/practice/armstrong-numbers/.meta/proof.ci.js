export const isArmstrongNumber = (input) => {
  // Normalize to BigInt so String(target) preserves exact digits beyond Number.MAX_SAFE_INTEGER.
  const target = BigInt(input);
  const digits = [...String(target)];
  const exponent = BigInt(digits.length);

  const digitPowerSum = digits.reduce(
    (sum, digit) => sum + BigInt(digit) ** exponent,
    0n,
  );

  return digitPowerSum === target;
};
