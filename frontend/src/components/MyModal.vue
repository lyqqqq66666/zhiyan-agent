<template>
  <div class="container" v-show="props.initialMessage">
    <input type="text" v-model="message" @input="emit('send', message)" />
    <button @click="closeModal">Close</button>
    <slot name="a"></slot>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
// import {  defineEmits } from 'vue'

const message = ref('')

const emit = defineEmits(['send', 'close'])
const props = defineProps({
  initialMessage: {
    type: Boolean,
    default: false,
  },
  username: {
    type: String,
    default: '',
  },
})

// 只监听 props.username（避免监听整个只读 props 对象）
watch(
  () => props.username,
  (newUsername) => {
    message.value = newUsername
  },
)

const closeModal = () => {
  emit('close', { active: false })
}
</script>

<style scoped>
.container {
  width: 500px;
  height: 300px;
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  color: #000;
  background-color: rgb(233, 233, 235);
}
button {
  position: absolute;
  bottom: 10px;
  right: 10px;
  padding: 5px 10px;
  background-color: rgb(51, 126, 204);
  color: #fff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
}
button:hover {
  background-color: rgb(41, 102, 166);
}
</style>
