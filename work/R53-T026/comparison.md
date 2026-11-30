Method: the reference builds the root bit by bit; yours halves a search range.
Readability: binary search is easier to follow.
Operations: the reference uses shifts, addition and subtraction; yours multiplies at each step.
Limit: the reference returns 255 instead of 256 for 65536. Try yours with that input before claiming it works.