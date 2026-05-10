-- 创建数据库
CREATE DATABASE IF NOT EXISTS mianba DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE mianba;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    username VARCHAR(255),
    password_hash VARCHAR(255),
    nickname VARCHAR(255),
    avatar TEXT,
    phone VARCHAR(512),
    phone_hash VARCHAR(64),
    email VARCHAR(255),
    membership_type VARCHAR(50) DEFAULT 'free',
    membership_expire_at DATETIME,
    usage_audio_seconds INT DEFAULT 0,
    usage_count INT DEFAULT 0,
    invite_code VARCHAR(20),
    invited_by VARCHAR(255),
    invite_count INT DEFAULT 0,
    invite_bonus INT DEFAULT 0,
    cocoa_beans INT DEFAULT 0,
    mianbeans INT DEFAULT 0,
    last_sign_date DATE,
    consecutive_days INT DEFAULT 0,
    pdf_quota INT DEFAULT 0,
    copy_quota INT DEFAULT 0,
    mock_quota INT DEFAULT 0,
    nickname_colors VARCHAR(50) DEFAULT NULL,
    last_login_at DATETIME,
    login_count INT DEFAULT 0,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_username (username),
    INDEX idx_phone (phone),
    INDEX idx_phone_hash (phone_hash),
    INDEX idx_invite_code (invite_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 兼容旧表：如果 nickname_colors 列不存在则添加（首次部署可跳过）
-- ALTER TABLE users ADD COLUMN nickname_colors VARCHAR(50) DEFAULT NULL AFTER mock_quota;

-- 2. 用户签到日期表（替代原 signed_days 数组）
CREATE TABLE IF NOT EXISTS user_signed_days (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    sign_date DATE NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_user_date (user_id, sign_date),
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. 商品表
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    type VARCHAR(50) NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    times INT,
    max_duration INT,
    expire_days INT,
    review_times INT,
    mock_times INT,
    plan_id VARCHAR(100),
    level VARCHAR(50) DEFAULT 'basic',
    priority TINYINT(1) DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_product_id (product_id),
    INDEX idx_type (type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. 会员套餐表
CREATE TABLE IF NOT EXISTS membership_plans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plan_id VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    duration_days INT,
    review_weekly INT,
    mock_weekly INT,
    max_duration INT,
    level VARCHAR(50) DEFAULT 'basic',
    priority TINYINT(1) DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_plan_id (plan_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. 用户配额汇总表
CREATE TABLE IF NOT EXISTS user_quotas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    review_quota INT DEFAULT 0,
    mock_quota INT DEFAULT 0,
    review_premium INT DEFAULT 0,
    review_basic INT DEFAULT 0,
    mock_premium INT DEFAULT 0,
    mock_basic INT DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. 用户会员关系表
CREATE TABLE IF NOT EXISTS user_membership (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    plan_id VARCHAR(100),
    expire_at DATETIME,
    started_at DATETIME,
    review_used INT DEFAULT 0,
    mock_used INT DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_plan_id (plan_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. 用户配额明细记录表
CREATE TABLE IF NOT EXISTS user_quota_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    uuid VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    quota_type VARCHAR(50) NOT NULL,
    source VARCHAR(50),
    remaining INT NOT NULL,
    expires_at DATETIME,
    created_at DATETIME NOT NULL,
    order_id VARCHAR(255),
    max_duration INT,
    level VARCHAR(50),
    can_export BOOLEAN DEFAULT FALSE,
    no_watermark BOOLEAN DEFAULT FALSE,
    copy_allowed BOOLEAN DEFAULT FALSE,
    priority BOOLEAN DEFAULT FALSE,
    history_keep_months INT,
    product_id VARCHAR(100),
    INDEX idx_uuid (uuid),
    INDEX idx_user_id (user_id),
    INDEX idx_quota_type (quota_type),
    INDEX idx_expires_at (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. 订单表
CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    product_id VARCHAR(100),
    product_type VARCHAR(50),
    product_name VARCHAR(255),
    quantity INT DEFAULT 1,
    amount DECIMAL(10, 2) NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    payment_type VARCHAR(50),
    payment_method VARCHAR(50),
    transaction_id VARCHAR(255),
    client_ip VARCHAR(50),
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    paid_at DATETIME,
    INDEX idx_order_id (order_id),
    INDEX idx_user_id (user_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. 面试复盘记录表
CREATE TABLE IF NOT EXISTS interview_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    audio_filename VARCHAR(255),
    audio_duration INT,
    tos_url TEXT,
    asr_task_id VARCHAR(255),
    raw_text TEXT,
    full_text TEXT,
    speaker_roles JSON,
    qa_pairs JSON,
    analysis_result JSON,
    summary JSON,
    can_export TINYINT(1) DEFAULT 0,
    can_copy TINYINT(1) DEFAULT 0,
    status VARCHAR(50) DEFAULT 'pending',
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    INDEX idx_record_id (record_id),
    INDEX idx_user_id (user_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. 用户背景表
CREATE TABLE IF NOT EXISTS user_backgrounds (
    id INT AUTO_INCREMENT PRIMARY KEY,
    background_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    doc_type VARCHAR(50),
    original_filename VARCHAR(255),
    file_type VARCHAR(50),
    tos_url TEXT,
    extracted_text LONGTEXT,
    text_length INT,
    is_active BOOLEAN DEFAULT FALSE,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    INDEX idx_background_id (background_id),
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. 使用日志表
CREATE TABLE IF NOT EXISTS usage_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    action VARCHAR(255),
    details JSON,
    created_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_action (action),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. 分析任务表
CREATE TABLE IF NOT EXISTS analysis_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    task_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    type VARCHAR(50),
    status VARCHAR(50) DEFAULT 'pending',
    input_data JSON,
    result JSON,
    error_message TEXT,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    INDEX idx_task_id (task_id),
    INDEX idx_user_id (user_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. 收藏表
CREATE TABLE IF NOT EXISTS favorites (
    id INT AUTO_INCREMENT PRIMARY KEY,
    favorite_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    qa_index INT DEFAULT -1,
    created_at DATETIME NOT NULL,
    UNIQUE KEY uk_user_record_qa (user_id, record_id, qa_index),
    INDEX idx_user_id (user_id),
    INDEX idx_record_id (record_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. 浏览历史表
CREATE TABLE IF NOT EXISTS browse_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    history_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    viewed_at DATETIME NOT NULL,
    INDEX idx_history_id (history_id),
    INDEX idx_user_id (user_id),
    INDEX idx_record_id (record_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. 模拟面试会话表
CREATE TABLE IF NOT EXISTS mock_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    title VARCHAR(255),
    questions JSON,
    optimized_answers JSON,
    status VARCHAR(50) DEFAULT 'pending',
    current_index INT DEFAULT 0,
    total_score INT DEFAULT 0,
    position VARCHAR(255),
    level VARCHAR(50),
    config JSON,
    created_at DATETIME NOT NULL,
    updated_at DATETIME,
    ended_at DATETIME,
    completed_at DATETIME,
    INDEX idx_session_id (session_id),
    INDEX idx_user_id (user_id),
    INDEX idx_status (status),
    INDEX idx_record_id (record_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. 模拟面试问答记录表
CREATE TABLE IF NOT EXISTS mock_responses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    response_id VARCHAR(255) NOT NULL UNIQUE,
    session_id VARCHAR(255) NOT NULL,
    question_index INT NOT NULL,
    user_answer TEXT,
    ai_score INT,
    ai_feedback TEXT,
    optimized_reference TEXT,
    created_at DATETIME NOT NULL,
    INDEX idx_response_id (response_id),
    INDEX idx_session_id (session_id),
    INDEX idx_question_index (question_index)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. 模拟面试报告表
CREATE TABLE IF NOT EXISTS mock_interview_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    report_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    record_id VARCHAR(255),
    title VARCHAR(255),
    audio_filename VARCHAR(255),
    qa_pairs JSON,
    total_score INT,
    max_score INT,
    status VARCHAR(50) DEFAULT 'pending',
    audio_urls JSON,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    INDEX idx_report_id (report_id),
    INDEX idx_user_id (user_id),
    INDEX idx_record_id (record_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 18. 用户反馈表
CREATE TABLE IF NOT EXISTS user_feedbacks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    type VARCHAR(50),
    content TEXT NOT NULL,
    contact VARCHAR(255),
    reply TEXT,
    created_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 19. 公开反馈表
CREATE TABLE IF NOT EXISTS public_feedbacks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255),
    name VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 20. 反馈表
CREATE TABLE IF NOT EXISTS feedbacks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    avatar VARCHAR(255),
    field VARCHAR(50),
    content TEXT NOT NULL,
    created_at DATETIME NOT NULL,
    admin_reply TEXT,
    admin_reply_at DATETIME,
    likes INT DEFAULT 0,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 21. 问卷提交表
CREATE TABLE IF NOT EXISTS quiz_submissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    q1 VARCHAR(255) NOT NULL,
    q2 VARCHAR(255) NOT NULL,
    q3 VARCHAR(255) NOT NULL,
    q4_review INT NOT NULL,
    q4_mock INT NOT NULL,
    q5 TEXT NOT NULL,
    q6 TEXT NOT NULL,
    q7 TEXT NOT NULL,
    q8 TEXT,
    q9 INT NOT NULL,
    submitted_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 22. 简历评估历史记录表
CREATE TABLE IF NOT EXISTS resume_evaluation_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id VARCHAR(255) NOT NULL UNIQUE,
    user_id VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255),
    position_type VARCHAR(50) DEFAULT '技术开发',
    total_score INT DEFAULT 0,
    summary TEXT,
    result_json LONGTEXT NOT NULL,
    created_at DATETIME NOT NULL,
    INDEX idx_record_id (record_id),
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
