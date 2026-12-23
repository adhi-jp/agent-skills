<?php

use Shop\Checkout;
use Shop\EventBus;
use Shop\Listener\MailPaymentProblem;
use Shop\Listener\PlaceHold;
use Shop\Listener\ReleaseHold;
use Shop\Stock\HoldRepository;

require __DIR__ . '/../vendor/autoload.php';

$holds = new HoldRepository(new PDO(getenv('SHOP_DSN') ?: 'sqlite:' . __DIR__ . '/../shop.db'));
$settings = require __DIR__ . '/../config/holds.php';

$bus = new EventBus(require __DIR__ . '/../config/events.php', [
    PlaceHold::class => new PlaceHold($holds, $settings['minutes']),
    ReleaseHold::class => new ReleaseHold($holds),
    MailPaymentProblem::class => new MailPaymentProblem(),
]);

return [
    EventBus::class => $bus,
    HoldRepository::class => $holds,
    Checkout::class => new Checkout($bus),
];
