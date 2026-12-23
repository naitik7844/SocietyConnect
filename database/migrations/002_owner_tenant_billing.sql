-- ==============================================================================
-- Migration: 002_owner_tenant_billing.sql
-- Description: Owner & Tenant Billing Management Module Schema
-- Tables: bill_categories, bills, bill_allocations, late_fees, bill_payments,
--         payment_receipts, bill_attachments, billing_notifications
-- ==============================================================================

-- 14. Bill Categories table
CREATE TABLE IF NOT EXISTS bill_categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    category_type VARCHAR(50) NOT NULL, -- Flat-Level, Owner-Specific, Tenant-Specific
    default_assignment VARCHAR(20) DEFAULT 'Both', -- Owner, Tenant, Both
    description VARCHAR(255) NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. Bills table (Utility and Owner/Tenant Specific Bills)
CREATE TABLE IF NOT EXISTS bills (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bill_number VARCHAR(50) NOT NULL UNIQUE,
    flat_id INT NOT NULL,
    category_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    description TEXT NULL,
    billing_period VARCHAR(100) NULL,
    billing_period_start DATE NULL,
    billing_period_end DATE NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    assigned_to VARCHAR(20) NOT NULL DEFAULT 'Both', -- Owner, Tenant, Both
    split_type VARCHAR(20) DEFAULT 'None', -- None, Equal, Percentage, Fixed
    issue_date DATE NOT NULL,
    due_date DATE NOT NULL,
    status VARCHAR(30) DEFAULT 'Unpaid', -- Unpaid, Partially Paid, Paid, Overdue, Cancelled
    late_fee_type VARCHAR(20) DEFAULT 'None', -- None, Fixed, Percentage
    late_fee_rate DECIMAL(10, 2) DEFAULT 0.00,
    is_recurring TINYINT(1) DEFAULT 0,
    recurring_frequency VARCHAR(20) NULL,
    created_by_user_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    cancelled_at TIMESTAMP NULL,
    cancelled_by_user_id INT NULL,
    cancellation_reason TEXT NULL,
    FOREIGN KEY (flat_id) REFERENCES flats(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES bill_categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (cancelled_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_bills_flat_id (flat_id),
    INDEX idx_bills_status (status),
    INDEX idx_bills_due_date (due_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. Bill Allocations table (Preserves historical user identity when tenants move)
CREATE TABLE IF NOT EXISTS bill_allocations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bill_id INT NOT NULL,
    user_id INT NOT NULL,
    recipient_role VARCHAR(20) NOT NULL, -- Owner, Tenant
    allocated_amount DECIMAL(10, 2) NOT NULL,
    allocated_percentage DECIMAL(5, 2) NULL,
    amount_paid DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    status VARCHAR(30) DEFAULT 'Unpaid', -- Unpaid, Partially Paid, Paid, Overdue, Cancelled
    notes VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    INDEX idx_alloc_user_id (user_id),
    INDEX idx_alloc_bill_id (bill_id),
    INDEX idx_alloc_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. Late Fees table
CREATE TABLE IF NOT EXISTS late_fees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bill_id INT NOT NULL,
    allocation_id INT NULL,
    fee_type VARCHAR(20) NOT NULL, -- Fixed, Percentage
    fee_rate DECIMAL(10, 2) NOT NULL,
    fee_amount DECIMAL(10, 2) NOT NULL,
    applied_date DATE NOT NULL,
    is_waived TINYINT(1) NOT NULL DEFAULT 0,
    waived_by_user_id INT NULL,
    waived_at TIMESTAMP NULL,
    waiver_reason TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE,
    FOREIGN KEY (allocation_id) REFERENCES bill_allocations(id) ON DELETE CASCADE,
    FOREIGN KEY (waived_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_late_fees_bill (bill_id),
    INDEX idx_late_fees_alloc (allocation_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 18. Bill Payments table (Full and Partial Payment Tracking & Verification)
CREATE TABLE IF NOT EXISTS bill_payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bill_id INT NOT NULL,
    allocation_id INT NOT NULL,
    user_id INT NOT NULL,
    amount_paid DECIMAL(10, 2) NOT NULL,
    payment_method VARCHAR(50) NOT NULL, -- Cash, UPI, Bank Transfer, Cheque, Online
    transaction_reference VARCHAR(100) NULL,
    payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(30) NOT NULL DEFAULT 'Pending Verification', -- Pending Verification, Verified, Rejected
    verified_by_user_id INT NULL,
    verified_at TIMESTAMP NULL,
    notes TEXT NULL,
    attachment_path VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE,
    FOREIGN KEY (allocation_id) REFERENCES bill_allocations(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (verified_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_bp_allocation_id (allocation_id),
    INDEX idx_bp_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 19. Payment Receipts table
CREATE TABLE IF NOT EXISTS payment_receipts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    payment_id INT NOT NULL UNIQUE,
    receipt_number VARCHAR(50) NOT NULL UNIQUE,
    receipt_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    issued_by_user_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (payment_id) REFERENCES bill_payments(id) ON DELETE CASCADE,
    FOREIGN KEY (issued_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 20. Bill Attachments table
CREATE TABLE IF NOT EXISTS bill_attachments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bill_id INT NOT NULL,
    file_path VARCHAR(255) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_size INT NULL,
    mime_type VARCHAR(100) NULL,
    uploaded_by_user_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 21. Billing Notifications table
CREATE TABLE IF NOT EXISTS billing_notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    bill_id INT NULL,
    title VARCHAR(150) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(50) NOT NULL,
    is_read TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE,
    INDEX idx_bn_user_read (user_id, is_read)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

