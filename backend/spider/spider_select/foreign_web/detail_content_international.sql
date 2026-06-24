DROP TABLE IF EXISTS `detail_content_international`;
CREATE TABLE `detail_content_international` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT '主键',
  `detail_url` varchar(1000) NOT NULL COMMENT '详情链接',
  `title` varchar(500) DEFAULT NULL COMMENT '标题',
  `content_text` longtext COMMENT '正文文本',
  `content_html` longtext COMMENT '正文HTML',
  `image_url` varchar(1000) DEFAULT NULL COMMENT '图片URL',
  `fetched_at` datetime DEFAULT CURRENT_TIMESTAMP COMMENT '抓取时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uniq_detail_url` (`detail_url`(768)),
  KEY `idx_fetched_at` (`fetched_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='国际新闻正文表';

