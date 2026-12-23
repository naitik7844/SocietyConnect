-- ==============================================================================
-- Migration: 003_razorpay_gateway.sql
-- Description: Adds Razorpay online checkout and refund tracking columns to bill_payments
-- ==============================================================================

ALTER TABLE bill_payments
    ADD COLUMN IF NOT EXISTS currency VARCHAR(10) NOT NULL DEFAULT 'INR' AFTER amount_paid,
    ADD COLUMN IF NOT EXISTS gateway_name VARCHAR(50) NULL DEFAULT 'Manual' AFTER status,
    ADD COLUMN IF NOT EXISTS gateway_order_id VARCHAR(100) NULL AFTER gateway_name,
    ADD COLUMN IF NOT EXISTS gateway_payment_id VARCHAR(100) NULL AFTER gateway_order_id,
    ADD COLUMN IF NOT EXISTS gateway_signature VARCHAR(255) NULL AFTER gateway_payment_id,
    ADD COLUMN IF NOT EXISTS refund_id VARCHAR(100) NULL AFTER gateway_signature,
    ADD COLUMN IF NOT EXISTS refund_amount DECIMAL(10, 2) NULL DEFAULT 0.00 AFTER refund_id,
    ADD COLUMN IF NOT EXISTS refund_reason TEXT NULL AFTER refund_amount,
    ADD COLUMN IF NOT EXISTS refunded_at TIMESTAMP NULL AFTER refund_reason,
    ADD COLUMN IF NOT EXISTS refunded_by_user_id INT NULL AFTER refunded_at,
    ADD CONSTRAINT fk_bp_refunded_by FOREIGN KEY (refunded_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
    ADD INDEX idx_bp_gateway_order (gateway_order_id),
    ADD INDEX idx_bp_gateway_payment (gateway_payment_id);

