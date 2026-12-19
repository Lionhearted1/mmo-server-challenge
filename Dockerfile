# Render (or any Docker host): one container runs the game server on localhost UDP
# and the WebSocket bridge on $PORT, which serves the browser client.
FROM rust:1.93-slim-bookworm AS build
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY crates crates
COPY data data
COPY submissions/agi-is-here-bro-lionhearted1 game
# portable build: the build machine's CPU may differ from the one it runs on
RUN cargo build --release -p tide-bridge \
 && cd game && cargo build --release -p tide-server

FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /src/target/release/tide-bridge /app/bin/tide-bridge
COPY --from=build /src/game/target/release/tide-server /app/bin/tide-server
COPY submissions/agi-is-here-bro-lionhearted1/data game/data
COPY submissions/agi-is-here-bro-lionhearted1/web game/web
COPY submissions/agi-is-here-bro-lionhearted1/terrain.txt game/terrain.txt
COPY deploy/start.sh /app/start.sh
ENV PORT=10000
EXPOSE 10000
CMD ["/app/start.sh"]
