<?php

use Shop\Event\OrderCancelled;
use Shop\Event\OrderPlaced;
use Shop\Event\PaymentFailed;
use Shop\Listener\MailPaymentProblem;
use Shop\Listener\PlaceHold;
use Shop\Listener\ReleaseHold;

return [
    OrderPlaced::class => [PlaceHold::class],
    OrderCancelled::class => [ReleaseHold::class],
    PaymentFailed::class => [MailPaymentProblem::class],
];
