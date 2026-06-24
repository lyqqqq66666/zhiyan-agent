import mitt from 'mitt'

const emitter = mitt()
//on: 监听事件;all: 触发事件;off: 移除事件;emit: 触发事件
emitter.on('test-event', (message) => {
  console.log('Received test-event with message:', message)
})

export default emitter

emitter.emit('search', (value: string) => {
  console.log('Search value:', value)
})
