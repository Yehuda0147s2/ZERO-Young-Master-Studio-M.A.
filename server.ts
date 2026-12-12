import express from 'express';
import path from 'node:path';
import {createBridgeApp} from './src/server/app.ts';
import {resolveBindHost} from './src/server/security.ts';

async function startServer(): Promise<void> {
  const {app, rootDir} = createBridgeApp();

  if (process.env.NODE_ENV === 'production') {
    const distDir = path.join(rootDir, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  } else {
    const vitePromise = import('vite').then(({createServer: createViteServer}) =>
      createViteServer({
        server: {middlewareMode: true},
        appType: 'spa',
      })
    );
    app.use(async (req, res, next) => {
      try {
        const vite = await vitePromise;
        vite.middlewares(req, res, next);
      } catch (err) {
        next(err);
      }
    });
  }

  const port = Number(process.env.PORT) || 3000;
  const host = resolveBindHost();
  app.listen(port, host, () => {
    console.log(`ZERO CLI Bridge listening on http://${host}:${port}`);
  });
}

startServer().catch((err) => {
  console.error(err);
  process.exit(1);
});
