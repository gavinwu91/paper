import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({mode}) => {
  const target = loadEnv(mode, '.', 'PAPER_').PAPER_API_URL || 'http://127.0.0.1:8080'
  const proxy = Object.fromEntries(['/api','/login','/logout'].map(path => [path, {target, changeOrigin: true, autoRewrite: true}]))
  return {base:'/admin/', plugins:[vue()], server:{host:'127.0.0.1',port:5174,strictPort:true,proxy}, preview:{host:'127.0.0.1',port:4174,proxy}}
})

