<?php

namespace Shop\Listener;

use Shop\Event\PaymentFailed;

final class MailPaymentProblem
{
    public function __invoke(PaymentFailed $event): void
    {
        mail(
            $event->customerEmail,
            "Payment for order {$event->orderId} did not go through",
            "Reason: {$event->reason}\nYou can try again from your order page.",
        );
    }
}
