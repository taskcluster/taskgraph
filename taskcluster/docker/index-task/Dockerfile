FROM node:26-alpine@sha256:5f34ae846dc28d3666d2929d94301a3cf79ca946c36f467525ee869dfb171e33

ENV       NODE_ENV        production
RUN       mkdir /app
ADD       insert-indexes.js   /app/
ADD       package.json        /app/
ADD       yarn.lock           /app/
WORKDIR   /app
RUN       apk add --no-cache yarn && \
          yarn --frozen-lockfile && \
          yarn cache clean && \
          apk del yarn

ENTRYPOINT ["node"]
