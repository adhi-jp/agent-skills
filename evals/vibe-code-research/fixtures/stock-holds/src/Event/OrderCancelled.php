<?php

namespace Shop\Event;

final class OrderCancelled
{
    public function __construct(public readonly string $orderId)
    {
    }
}
