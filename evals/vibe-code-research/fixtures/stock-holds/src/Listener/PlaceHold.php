<?php

namespace Shop\Listener;

use Shop\Event\OrderPlaced;
use Shop\Stock\HoldRepository;

final class PlaceHold
{
    public function __construct(private HoldRepository $holds, private int $minutes)
    {
    }

    public function __invoke(OrderPlaced $event): void
    {
        $expiresAt = $event->at->modify("+{$this->minutes} minutes");
        foreach ($event->quantities as $sku => $units) {
            $this->holds->add($event->orderId, $sku, $units, $expiresAt);
        }
    }
}
