/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Pozwala buildowi przejść nawet gdy ESLint zgłosi warningi w CI -
  // testy ESLint odpalamy osobno przez `npm run lint`.
  eslint: { ignoreDuringBuilds: false },
  // Nie używamy obrazów zewnętrznych w MVP.
  images: { unoptimized: true },
};

export default nextConfig;
