// @ts-nocheck
function hold<T>(value: T): T {
  return value;
}

const yes = hold(true);

export const lineNever = hold((n: number) => n + 1);

export const lineRan = hold((n: number) => n + 1);

export const threeNever = hold((n: number) => {
  return n + 1;
});

export const threeRan = hold((n: number) => {
  return n + 1;
});

export const lineIfNever = hold((n: number) => (n ? 1 : 2));

export const lineIfRan = hold((n: number) => (n ? 1 : 2));

export const threeIfNever = hold((n: number) => {
  if (n) return 1;
  return 2;
});

export const threeIfRan = hold((n: number) => {
  if (n) return 1;
  return 2;
});

export const shortOfTwoRan = hold([
  (n: number) => n + 1,
  (n: number) => {
    const a = n + 1;
    const b = a + 1;
    return b;
  },
]);

export const longOfTwoRan = hold([
  (n: number) => n + 1,
  (n: number) => {
    const a = n + 1;
    const b = a + 1;
    return b;
  },
]);

export const sameLineNever = hold([(n: number) => n + 1, (n: number) => n + 2]);

export const sameLineFirstRan = hold([(n: number) => n + 1, (n: number) => n + 2]);

export const nestedNever = hold((n: number) => {
  const inner = hold(() => n);
  return inner;
});

export const nestedOuterRan = hold((n: number) => {
  const inner = hold(() => n);
  return inner;
});

export const objectNever = hold({
  one: (n: number) => n + 1,
  two(n: number) {
    return n + 2;
  },
});

export const objectOneRan = hold({
  one: (n: number) => n + 1,
  two(n: number) {
    return n + 2;
  },
});

export const objectTwoRan = hold({
  one: (n: number) => n + 1,
  two(n: number) {
    return n + 2;
  },
});

export const classNever = hold([
  (n: number) => n + 1,
  class {
    walk(n: number) {
      return n;
    }
  },
] as any[]);

export const classFunctionRan = hold([
  (n: number) => n + 1,
  class {
    walk(n: number) {
      return n;
    }
  },
] as any[]);

export const classMethodRan = hold([
  (n: number) => n + 1,
  class {
    walk(n: number) {
      return n;
    }
  },
] as any[]);

export const emptyNever = hold(() => {});

export const emptyRan = hold(() => {});

export const emptyRanBesideNever = hold([
  () => {},
  (n: number) => {
    const a = n + 1;
    const b = a + 1;
    return b;
  },
] as any[]);

export const emptyNeverBesideRan = hold([
  () => {},
  (n: number) => {
    const a = n + 1;
    const b = a + 1;
    return b;
  },
] as any[]);

export const directNever = (n: number) => n + 1;

export const directRan = (n: number) => n + 1;

export const directThreeNever = (n: number) => {
  return n + 1;
};

export const directThreeRan = (n: number) => {
  return n + 1;
};

export const belowNever =
  (n: number) => {
    return n + 1;
  };

export const belowRan =
  (n: number) => {
    return n + 1;
  };

export const functionNever = function (n: number) {
  return n + 1;
};

export const functionRan = function (n: number) {
  return n + 1;
};

export const defaultNever = hold((n: number, b = 1) => {
  return n + b;
});

export const defaultRan = hold((n: number, b = 1) => {
  return n + b;
});

export const creationIfNever = (yes ? (n: number) => n + 1 : (n: number) => n + 2);

export const creationIfRan = (yes ? (n: number) => n + 1 : (n: number) => n + 2);

export const creationIfThreeRan = (yes
  ? (n: number) => {
      return n + 1;
    }
  : undefined) as any;

export const creationAndNever = (yes && ((n: number) => n + 1));

export const chainFirstRan = Promise.resolve(1).finally(() => {}).then((n) => {
  return n;
}, (n) => {
  return n;
});

export const closeOpenNever = hold([(n: number) => {
  return n;
}, (n: number) => {
  return n + 1;
}]);

export const closeOpenFirstRan = hold([(n: number) => {
  return n;
}, (n: number) => {
  return n + 1;
}]);

export const closeOpenSecondRan = hold([(n: number) => {
  return n;
}, (n: number) => {
  return n + 1;
}]);

export const afterNever = hold([(n: number) => {
  return n;
}, yes ? 1 : 2] as any[]);

export const afterRan = hold([(n: number) => {
  return n;
}, yes ? 1 : 2] as any[]);

export const loopNever = hold((n: number[]) => { for (const x of n) hold(x); });

export const loopRan = hold((n: number[]) => { for (const x of n) hold(x); });

export const bodyBelowNever = hold((n: number) =>
  n + 1);

export const bodyBelowRan = hold((n: number) =>
  n + 1);

export const innerLineNever = hold(() => () => 1);

export const innerLineOuterRan = hold(() => () => 1);

export const named = hold(function twice(n: number) {
  return n * 2;
});

export const namedRan = hold(function twice(n: number) {
  return n * 2;
});

export const calledAtOnce = ((n: number) => {
  return n;
})(1);

export class Box {
  fieldLineNever = hold((n: number) => n + 1);

  fieldLineRan = hold((n: number) => n + 1);

  fieldThreeNever = hold((n: number) => {
    return n + 1;
  });

  fieldThreeRan = hold((n: number) => {
    return n + 1;
  });

  fieldShortOfTwoRan = hold([
    (n: number) => n + 1,
    (n: number) => {
      const a = n + 1;
      const b = a + 1;
      return b;
    },
  ]);

  fieldObjectTwoRan = hold({
    one: (n: number) => n + 1,
    two(n: number) {
      return n + 2;
    },
  });

  fieldClassMethodRan = hold([
    (n: number) => n + 1,
    class {
      walk(n: number) {
        return n;
      }
    },
  ] as any[]);

  fieldEmptyRan = hold(() => {});

  fieldDirectNever = (n: number) => n + 1;

  fieldDirectThreeRan = (n: number) => {
    return n + 1;
  };

  fieldBelowRan =
    (n: number) => {
      return n + 1;
    };

  fieldCreationIfRan = (yes ? (n: number) => n + 1 : (n: number) => n + 2);

  fieldAfterRan = hold([(n: number) => {
    return n;
  }, yes ? 1 : 2] as any[]);
}

export class Statics {
  static staticLineNever = hold((n: number) => n + 1);

  static staticLineRan = hold((n: number) => n + 1);

  static staticThreeNever = hold((n: number) => {
    return n + 1;
  });

  static staticThreeRan = hold((n: number) => {
    return n + 1;
  });

  static staticShortOfTwoRan = hold([
    (n: number) => n + 1,
    (n: number) => {
      const a = n + 1;
      const b = a + 1;
      return b;
    },
  ]);

  static staticObjectTwoRan = hold({
    one: (n: number) => n + 1,
    two(n: number) {
      return n + 2;
    },
  });

  static staticClassMethodRan = hold([
    (n: number) => n + 1,
    class {
      walk(n: number) {
        return n;
      }
    },
  ] as any[]);

  static staticEmptyRan = hold(() => {});

  static staticDirectNever = (n: number) => n + 1;

  static staticDirectThreeRan = (n: number) => {
    return n + 1;
  };

  static staticBelowRan =
    (n: number) => {
      return n + 1;
    };

  static staticCreationIfRan = (yes ? (n: number) => n + 1 : (n: number) => n + 2);

  static staticAfterRan = hold([(n: number) => {
    return n;
  }, yes ? 1 : 2] as any[]);
}

export class Pick {
  first = hold([() => 1, () => 2]);
  pickNever = this.flag ? () => 1 : () => 2;
  holdNever = hold(this.flag ? () => 1 : () => 2);
  holdRan = hold(this.flag ? () => 1 : () => 2);
  apartNever = hold(
    this.flag
      ? () => 1
      : () => 2,
  );
  beforeNever = hold(this.flag ? 1 : 2, () => 1);

  declare flag: boolean;
}

export class Unborn {
  unbornLineNever = hold((n: number) => n + 1);

  unbornThreeNever = hold((n: number) => {
    return n + 1;
  });

  unbornThreeIfNever = hold((n: number) => {
    if (n) return 1;
    return 2;
  });

  unbornEmptyNever = hold(() => {});

  unbornDirectThreeNever = (n: number) => {
    return n + 1;
  };

  twoNever = hold([() => 1, () => 2]);
  static middleRan = hold(() => 1);
  static middleNever = hold(() => 1);
  laterNever = hold(() => 1);
}

export const pair = () => 1, twin = () => 2;

export const ownBranchRan = yes ? (n: number) => (n ? 1 : 2) : null;

export const loweredRan = hold(yes?.x ?? ((n: number) => n + 1));

export const loweredNever = hold(yes?.x ?? ((n: number) => n + 1));

export const genericRan = hold(<
  T,
>(n: T) => {
  return n;
});

export const asyncRan = hold(async (n: number) => {
  return n;
});

export const getterRan = hold({
  get size() {
    return 1;
  },
  async *each() {
    yield 1;
  },
});

export const castRan = ((n: number) => n + 1) as any;

export const configRan = hold({
  port: yes || 3000,
  handler: (n: number) => {
    if (n) return 1;
    return 2;
  },
});

export const inlinePort = hold({ port: yes || 3000, handler: (n: number) => n + 1 });

export const halfRan = hold({
  both: (n: number) => (n ? 1 : 2),
  long: (n: number) => {
    const a = n + 1;
    return a;
  },
});

export const classFieldsRan = hold([() => 1, class {
  walk = () => 1;
  static make = () => 2;
  #none = 3;
}]);

export const multiParams = hold((
  a: number,
  b = 1,
) => {
  return a + b;
});

export const plainIfLine = hold((n: number) => { if (n) hold(n); });

export const besideNever = hold({
  pick: (n: number) => (n ? 1 : 2),
  save: (n: number) => {
    const a = n + 1;
    const b = a + 1;
    return b;
  },
});

export const besideThrew = hold({
  pick: (n: number) => (n ? 1 : 2),
  save: (n: any) => {
    const a = n.size;
    const b = a + 1;
    return b;
  },
});

export const besideRan = hold({
  pick: (n: number) => (n ? 1 : 2),
  save: (n: number) => {
    const a = n + 1;
    const b = a + 1;
    return b;
  },
});

export const besideEmptyNever = hold({
  pick: (n: number) => (n ? 1 : 2),
  stop: () => {},
});

export const besideEmptyRan = hold({
  pick: (n: number) => (n ? 1 : 2),
  stop: () => {},
});

export const besideDefaultNever = hold({
  pick: (n: number) => (n ? 1 : 2),
  add: (n: number, by = 1) => {
    return n + by;
  },
});

export const besideCreationNever = hold({
  pick: (n: number) => (n ? 1 : 2),
  other: yes ? (n: number) => (n ? 1 : 2) : null,
});

export const besideCloseOpenNever = hold([(n: number) => {
  return n + 1;
}, (n: number) => (n ? 1 : 2)]);
