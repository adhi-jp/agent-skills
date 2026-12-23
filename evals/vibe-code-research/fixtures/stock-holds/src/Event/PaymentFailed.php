<?php

namespace Shop\Event;

final class PaymentFailed
{
    public function __construct(
        public readonly string $orderId,
        public readonly string $customerEmail,
        public readonly string $reason,
    ) {
    }
}
