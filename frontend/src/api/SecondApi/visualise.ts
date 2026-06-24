import request from '../index'

export const getNetworkGraphData = async(days: number, domain: string) => {
  const res = await request.get('/public/network-graph', {
    params: {
      days,
      domain
    }
  })
  return res
}
