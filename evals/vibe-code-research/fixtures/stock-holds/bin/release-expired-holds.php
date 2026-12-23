<?php

use Shop\Stock\HoldRepository;

$container = require __DIR__ . '/../src/bootstrap.php';

$count = $container[HoldRepository::class]->deleteExpired(new DateTimeImmutable());
echo "released {$count} holds\n";
