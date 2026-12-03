#!/usr/bin/env bash
# Build and push multi-arch image to Docker Hub.
#
# Usage:
#   export DOCKERHUB_USER=myuser
#   ./scripts/publish-docker-image.sh
#
# Optional:
#   VERSION=0.1.0 PLATFORMS=linux/amd64 ./scripts/publish-docker-image.sh

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f docker/image.env ]]; then
  # shellcheck disable=SC1091
  source docker/image.env
fi

DOCKERHUB_USER="${DOCKERHUB_USER:-}"
VERSION="${VERSION:-}"
PLATFORMS="${PLATFORMS:-linux/amd64,linux/arm64}"
LOAD_LOCALLY="${LOAD_LOCALLY:-0}"
NO_LATEST="${NO_LATEST:-0}"

if [[ -z "$DOCKERHUB_USER" && -n "${DOCKER_IMAGE:-}" ]]; then
  DOCKERHUB_USER="${DOCKER_IMAGE%%/*}"
fi

if [[ -z "$DOCKERHUB_USER" ]]; then
  echo "Set DOCKERHUB_USER or copy docker/image.env.example to docker/image.env" >&2
  exit 1
fi

if [[ -z "$VERSION" ]]; then
  VERSION="$(grep -E '^version\s*=' pyproject.toml | head -1 | sed -E 's/.*"([^"]+)".*/\1/')"
  VERSION="${VERSION:-0.1.0}"
fi

IMAGE_REPO="docker.io/${DOCKERHUB_USER}/intune-endpoint-ux-exporter"

echo "Image: ${IMAGE_REPO}"
echo "Version tag: ${VERSION}"
echo "Platforms: ${PLATFORMS}"

TAG_ARGS=(-t "${IMAGE_REPO}:${VERSION}")
if [[ "$NO_LATEST" != "1" ]]; then
  TAG_ARGS+=(-t "${IMAGE_REPO}:latest")
fi

if [[ "$LOAD_LOCALLY" == "1" ]]; then
  docker build \
    --build-arg "VERSION=${VERSION}" \
    "${TAG_ARGS[@]}" \
    .
  exit 0
fi

BUILDER_NAME="intune-ux-exporter-buildx"
if ! docker buildx inspect "$BUILDER_NAME" >/dev/null 2>&1; then
  docker buildx create --name "$BUILDER_NAME" --use
else
  docker buildx use "$BUILDER_NAME"
fi

docker login docker.io

docker buildx build \
  --platform "$PLATFORMS" \
  --build-arg "VERSION=${VERSION}" \
  "${TAG_ARGS[@]}" \
  --push \
  .

echo ""
echo "Published:"
echo "  docker pull ${IMAGE_REPO}:${VERSION}"
if [[ "$NO_LATEST" != "1" ]]; then
  echo "  docker pull ${IMAGE_REPO}:latest"
fi
echo ""
echo "Hub page: https://hub.docker.com/r/${DOCKERHUB_USER}/intune-endpoint-ux-exporter"