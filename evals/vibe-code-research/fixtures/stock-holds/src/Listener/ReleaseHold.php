<?php

namespace Shop\Listener;

use Shop\Stock\HoldRepository;

final class ReleaseHold
{
    public function __construct(private HoldRepository $holds)
    {
    }

    public function __invoke(object $event): void
    {
        $this->holds->deleteForOrder($event->orderId);
    }
}
