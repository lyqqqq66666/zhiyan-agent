DROP TABLE IF EXISTS `detail_url_international`;
CREATE TABLE `detail_url_international` (
  `site_code` varchar(255) DEFAULT NULL COMMENT '网站代码',
  `name` varchar(255) NOT NULL COMMENT '网站名称',
  `title` varchar(255) NOT NULL COMMENT '标题',
  `detail_url` varchar(1000) DEFAULT NULL COMMENT '完整详情链接',
  `publish_time` varchar(255) NOT NULL COMMENT '发布日期',
  `catch_date` date DEFAULT NULL COMMENT '抓取日期',
  `keyword` varchar(255) DEFAULT NULL COMMENT '匹配的关键字',
  PRIMARY KEY (`title`,`publish_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
