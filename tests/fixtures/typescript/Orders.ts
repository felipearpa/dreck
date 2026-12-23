export class Orders {
  constructor(private readonly items: number[]) {}

  total(discount?: number): number {
    if (this.items.length === 0) return 0;
    const sum = this.items.reduce((a, b) => a + b, 0);
    return sum - (discount ?? 0);
  }

  label(count: number): string {
    switch (count) {
      case 0: return "none";
      case 1: return "one";
      default: return "many";
    }
  }
}

export const describe = (orders: Orders): string => orders.label(1);
