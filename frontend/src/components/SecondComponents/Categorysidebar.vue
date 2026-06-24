<template>
  <div class="category-section">
    <div class="sidebar-header">我的仪表盘</div>
    <div class="category-header">
      <span class="label" @click="toggleCategoryList">
        <el-icon class="btn-icon" :class="{ 'rotate-icon': !isCategoryListVisible }">
          <CaretBottom />
        </el-icon>
        分类
      </span>
      <el-icon class="add-icon" @click="$emit('add-category')"><Plus /></el-icon>
    </div>
    <ul class="category-list" v-show="isCategoryListVisible">
      <li
        class="category-item"
        :class="{ active: selectedCategory === 'all' }"
        @click="$emit('select-category', 'all')"
      >
        <span>全部</span>
      </li>

      <li
        v-for="cat in categories"
        :key="cat.id"
        class="category-item"
        :class="{ active: selectedCategory === cat.id }"
        @click="$emit('select-category', cat.id)"
      >
        <span>{{ cat.name }}</span>

        <el-dropdown trigger="click" class="more-options" @click.stop>
          <span class="el-dropdown-link">
            <el-icon><MoreFilled /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="$emit('rename', cat)">重命名</el-dropdown-item>
              <el-dropdown-item class="danger-text" @click="$emit('delete', cat)">删除</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { CaretBottom, Plus, MoreFilled } from '@element-plus/icons-vue';

interface Category {
  id: string;
  name: string;
}

interface Props {
  categories: Category[];
  selectedCategory: string;
}

const props = defineProps<Props>();

const emit = defineEmits<{
  'add-category': [];
  'select-category': [categoryId: string];
  'rename': [category: Category];
  'delete': [category: Category];
}>();

const isCategoryListVisible = ref(false);

const toggleCategoryList = () => {
  isCategoryListVisible.value = !isCategoryListVisible.value;
};
</script>

<style scoped>
.category-section {
  width: 100%;
}
.sidebar-header {
  padding: 10px 10px;
}
.category-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 10px;
  color: #303133;
  font-weight: bold;
  font-size: 14px;
  cursor: pointer;
}
.category-header .add-icon {
  color: #909399;
}
.btn-icon {
  transition: transform 0.3s ease;
}
.btn-icon.rotate-icon {
  transform: rotate(-90deg);
}
.category-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.category-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 20px;
  margin-bottom: 4px;
  border-radius: 6px;
  cursor: pointer;
  color: #606266;
  font-size: 14px;
  transition: background-color 0.2s;
  position: relative; /* 为了定位 dropdown */
}
.category-item:hover {
  background-color: #f5f7fa;
}
.category-item.active {
  background-color: #e1e1e1; /* 截图中的灰色选中态 */
  font-weight: 500;
  color: #303133;
}
.el-dropdown-link {
  cursor: pointer;
  color: #909399;
  display: flex;
  align-items: center;
}
/* Dropdown 样式覆盖 */
.danger-text {
  color: #f56c6c;
}
</style>
