import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [
    {
      name: 'block-real-api-during-testing',

      configurePreviewServer(server) {
        server.middlewares.use((req, res, next) => {
          const pathname = (req.url ?? '').split('?')[0]

          if (
            pathname === '/api' ||
            pathname.startsWith('/api/')
          ) {
            res.statusCode = 403
            res.setHeader(
              'Content-Type',
              'application/json',
            )

            res.end(JSON.stringify({
              detail:
                'Real API access is disabled during testing.',
            }))

            return
          }

          next()
        })
      },
    },
  ],

  preview: {
    host: '127.0.0.1',
    port: 5174,
    strictPort: true,
  },
})
