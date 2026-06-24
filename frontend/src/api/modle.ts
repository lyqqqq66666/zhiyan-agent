import request from './index'

export const createModel = (data: any) => {
  return request.post('/model', data)
}
