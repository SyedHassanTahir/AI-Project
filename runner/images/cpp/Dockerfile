FROM alpine:3.20
RUN apk add --no-cache g++ musl-dev
WORKDIR /work
USER 65534:65534
CMD ["g++", "--version"]
