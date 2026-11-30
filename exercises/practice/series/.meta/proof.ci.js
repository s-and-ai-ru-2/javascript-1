export class Series {
  constructor(numberString) {
    if (!numberString) {
      throw new Error('series cannot be empty');
    }

    this.numberString = numberString;
    this.digits = this.getDigits();
  }

  getDigits() {
    return [...this.numberString].map((digit) => parseInt(digit, 10));
  }

  slices(sliceSize) {
    if (sliceSize < 0) {
      throw new Error('slice length cannot be negative');
    }

    if (sliceSize === 0) {
      throw new Error('slice length cannot be zero');
    }

    if (sliceSize > this.digits.length) {
      throw new Error('slice length cannot be greater than series length');
    }

    // Invariant: 1 <= sliceSize <= this.digits.length, so valid window start
    // indices span [0, this.digits.length - sliceSize] inclusive.
    const lastStart = this.digits.length - sliceSize;
    const windows = [];
    for (let start = 0; start <= lastStart; start += 1) {
      windows.push(this.digits.slice(start, start + sliceSize));
    }

    return windows;
  }
}
