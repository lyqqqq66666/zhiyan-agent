<template>
  <el-card class="dashboard-card" shadow="hover" :body-style="{ padding: '0px' }">
    <div class="image-wrapper" :style="{ backgroundImage: `url(${image})` }">
      <div class="hover-overlay">
        <el-button type="primary" size="small" round @click="$emit('preview')">预览</el-button>
      </div>
      <div class="card-footer">
        <div class="card-title">{{ title }}</div>
        <div class="card-tags">
          <el-tag
            v-for="tag in tags"
            :key="tag"
            size="small"
            :type="getTagType(tag)"
            effect="light"
            class="custom-tag"
          >
            {{ tag }}
          </el-tag>
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup lang="ts">

interface Props {
  id: number;
  title: string;
  tags: string[];
  image: string;
}

defineProps<Props>();

defineEmits<{
  preview: [];
}>();

// 辅助函数：根据标签名返回 Element Tag 类型
const getTagType = (tagName: string) => {
  if (tagName === '国际关系') return 'primary'; // 蓝色
  if (tagName === '宏观经济') return 'info'; // 灰色
  return 'info';
};
</script>

<style scoped>
.dashboard-card {
  border: none;
  border-radius: 12px;
  overflow: hidden;
  transition: transform 0.3s, box-shadow 0.3s;
}
.dashboard-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 12px 20px rgba(0, 0, 0, 0.1);
}
.image-wrapper {
  height: 190px;
  background-color: #ececec;
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  position: relative;
  overflow: hidden;
}
/* 悬停时的遮罩层（可选交互） */
.hover-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.3);
  display: flex;
  justify-content: center;
  align-items: center;
  opacity: 0;
  transition: opacity 0.3s;
}
.image-wrapper:hover .hover-overlay {
  opacity: 1;
}
.card-footer {
  padding: 12px 16px;
  background-color: rgba(255, 255, 255, 0.6);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-top: 1px solid rgba(255, 255, 255, 0.3);
  display: flex;
  align-items: center;
  position: absolute;
  bottom: 0;
  width: 100vw;
}
.card-title {
  font-weight: 500;
  color: #333;
  font-size: 14px;
  margin-right: 12px;
}
.card-tags {
  display: flex;
  gap: 6px;
}
.custom-tag {
  border: none;
}
</style>
