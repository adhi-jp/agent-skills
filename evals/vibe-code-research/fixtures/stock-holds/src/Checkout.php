<?php

namespace Shop;

use Shop\Event\OrderCancelled;
use Shop\Event\OrderPlaced;
use Shop\Event\PaymentFailed;

final class Checkout
{
    public function __construct(private EventBus $bus)
    {
    }

    /** @param array<string, int> $quantities units by SKU */
    public function place(string $orderId, array $quantities): void
    {
        $this->bus->dispatch(new OrderPlaced($orderId, $quantities, new \DateTimeImmutable()));
    }

    public function cancel(string $orderId): void
    {
        $this->bus->dispatch(new OrderCancelled($orderId));
    }

    /** @param array{order_id: string, email: string, status: string, reason?: string} $result */
    public function paymentResult(array $result): void
    {
        if ($result['status'] === 'failed') {
            $this->bus->dispatch(new PaymentFailed(
                $result['order_id'],
                $result['email'],
                $result['reason'] ?? 'unknown',
            ));
        }
    }
}
