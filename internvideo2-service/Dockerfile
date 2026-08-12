# GPU base image with CUDA — swap tag to match your driver/CUDA version
FROM nvidia/cuda:12.1.0-runtime-ubuntu22.04

RUN apt-get update && apt-get install -y \
    python3.10 python3-pip ffmpeg git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# Clone InternVideo2 and drop your downloaded checkpoint into ./checkpoints
# RUN git clone https://github.com/OpenGVLab/InternVideo.git

COPY app.py .

EXPOSE 9001
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "9001"]
