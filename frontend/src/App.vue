<script setup lang="ts">
import { RouterView } from 'vue-router'
import { customRef } from 'vue'
import { ElConfigProvider } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'

const locale = zhCn
</script>

<template>
  <el-config-provider :locale="locale">
    <main>
      <RouterView />
    </main>
  </el-config-provider>
</template>

<style>
/* 让 app 和 main 占满屏幕 */
#app {
  height: 100vh;

  margin: 0 0;
  padding: 0 0;
  padding-left: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}
/* main 占满屏幕并居中内容 */
main {
  width: 100vw;
  min-height: 100vh;
  display: flex;
  margin: 0;
  padding: 0;
}
</style>
