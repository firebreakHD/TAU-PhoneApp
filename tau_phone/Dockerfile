FROM debian:trixie-slim AS detector
ADD https://files.pythonhosted.org/packages/5b/a4/8d499e9894afd3eed26765bdae13ee61e65b83d959662aacf8eed0829115/webrtcvad_wheels-2.0.14.post1-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl /vad.whl
FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends liblinphone12 python3-aiohttp espeak-ng ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=detector /vad.whl /tmp/vad.whl
RUN echo '70176f1a20edb64d55616161361b0f71105a16041b1e205685c8af3f7c8dc727  /tmp/vad.whl' | sha256sum -c - && python3 -m zipfile -e /tmp/vad.whl /usr/local/lib/python3.13/dist-packages
WORKDIR /app
COPY . .
CMD ["python3","-u","main.py"]
