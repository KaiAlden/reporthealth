CREATE DATABASE IF NOT EXISTS reporthealth DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

USE reporthealth;

CREATE TABLE IF NOT EXISTS report_conversation (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '自增主键',
    report_id VARCHAR(128) NOT NULL COMMENT '前端传入的报告唯一ID，同一报告对应同一段对话',
    report_json JSON NOT NULL COMMENT '当前检测报告完整JSON内容（含舌象与五型内容）',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '对话首次创建时间（YYYY-MM-DD HH:MM:SS）',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '对话最近更新时间（YYYY-MM-DD HH:MM:SS）',
    UNIQUE KEY uk_report_id (report_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报告解读对话主表：记录每份报告对应的对话及报告快照';

CREATE TABLE IF NOT EXISTS report_message (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '自增主键，同时用于保证消息顺序',
    report_id VARCHAR(128) NOT NULL COMMENT '所属报告ID，关联 report_conversation.report_id',
    role VARCHAR(32) NOT NULL COMMENT '消息角色：user（用户提问）或 assistant（助手回答）',
    content TEXT NOT NULL COMMENT '消息正文内容',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '消息创建时间（YYYY-MM-DD HH:MM:SS）',
    KEY idx_report_id (report_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报告解读消息明细表：按顺序记录总览与多轮问答内容';
