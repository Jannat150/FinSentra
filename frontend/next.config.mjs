const defaultApi = process.env.NODE_ENV === "production"
  ? "https://finsentra-fv7e.onrender.com"
  : "http://localhost:8000";
const api = process.env.API_URL || defaultApi;
export default {
  output: "standalone",
  rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
};
