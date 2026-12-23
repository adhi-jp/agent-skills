<?php

namespace Shop;

final class EventBus
{
    /**
     * @param array<class-string, list<class-string>> $map
     * @param array<class-string, callable> $listeners
     */
    public function __construct(private array $map, private array $listeners)
    {
    }

    public function dispatch(object $event): void
    {
        foreach ($this->map[$event::class] ?? [] as $listener) {
            ($this->listeners[$listener])($event);
        }
    }
}
