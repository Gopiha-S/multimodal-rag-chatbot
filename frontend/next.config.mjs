/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';
    return [
      {
        source: '/uploads/:path*',
        destination: `${apiBase}/files/uploads/:path*`,
      },
      {
        source: '/files/:path*',
        destination: `${apiBase}/files/:path*`,
      },
    ];
  },
};

export default nextConfig;

