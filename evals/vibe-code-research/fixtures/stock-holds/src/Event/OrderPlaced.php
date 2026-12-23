<?php

namespace Shop\Event;

final class OrderPlaced
{
    /** @param array<string, int> $quantities units by SKU */
    public function __construct(
        public readonly string $orderId,
        public readonly array $quantities,
        public readonly \DateTimeImmutable $at,
    ) {
    }
}
