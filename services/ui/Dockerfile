# Build with the repository root as context.
FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build
WORKDIR /ui
COPY services/ui/package.json services/ui/package-lock.json ./
RUN npm ci --no-fund
COPY services/ui/index.html services/ui/tsconfig.json services/ui/vite.config.ts services/ui/eslint.config.mjs ./
COPY services/ui/src src
COPY services/ui/public public
COPY services/ui/tests tests
COPY services/ui/scripts scripts
RUN npm run lint && npm test && npm run typecheck && npm run build

FROM nginx:1.30.8-alpine@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3
COPY --from=build /ui/dist /usr/share/nginx/html
COPY services/ui/nginx.conf /etc/nginx/a1.conf
COPY --chmod=0555 services/ui/start.sh /usr/local/bin/start-a1-ui
USER 101:101
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/ready"]
ENTRYPOINT ["/usr/local/bin/start-a1-ui"]
