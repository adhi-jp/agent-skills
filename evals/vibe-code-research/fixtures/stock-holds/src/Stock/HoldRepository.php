<?php

namespace Shop\Stock;

final class HoldRepository
{
    public function __construct(private \PDO $db)
    {
    }

    public function add(string $orderId, string $sku, int $units, \DateTimeImmutable $expiresAt): void
    {
        $this->db
            ->prepare('INSERT INTO holds (order_id, sku, units, expires_at) VALUES (?, ?, ?, ?)')
            ->execute([$orderId, $sku, $units, $expiresAt->getTimestamp()]);
    }

    public function deleteForOrder(string $orderId): void
    {
        $this->db->prepare('DELETE FROM holds WHERE order_id = ?')->execute([$orderId]);
    }

    public function deleteExpired(\DateTimeImmutable $now): int
    {
        $statement = $this->db->prepare('DELETE FROM holds WHERE expires_at <= ?');
        $statement->execute([$now->getTimestamp()]);
        return $statement->rowCount();
    }

    public function available(string $sku): int
    {
        $statement = $this->db->prepare(
            'SELECT stock.units - COALESCE((SELECT SUM(units) FROM holds WHERE holds.sku = stock.sku), 0)
             FROM stock WHERE stock.sku = ?'
        );
        $statement->execute([$sku]);
        return (int) $statement->fetchColumn();
    }
}
