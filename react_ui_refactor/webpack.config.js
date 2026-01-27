// AI-Generated boilerplate webpack configuration for a React + TypeScript project
const path = require("path");
const HtmlWebpackPlugin = require("html-webpack-plugin");
const ReactRefreshWebpackPlugin = require("@pmmmwh/react-refresh-webpack-plugin");
const webpack = require("webpack");

module.exports = (env, argv) => {
  const isDev = argv.mode !== "production";

  return {
    entry: path.resolve(__dirname, "src", "index.tsx"),
    output: {
      path: path.resolve(__dirname, "public"),
      filename: "bundle.js",
      publicPath: "/",
      clean: true
    },
    resolve: {
      extensions: [".ts", ".tsx", ".js"]
    },
    module: {
      rules: [
        {
          test: /\.(ts|tsx|js)$/,
          exclude: /node_modules/,
          use: {
            loader: "babel-loader",
            options: {
              plugins: isDev ? ["react-refresh/babel"] : []
            }
          }
        },
        {
          test: /\.css$/,
          use: ["style-loader", "css-loader"]
        }
      ]
    },
    plugins: [
      new HtmlWebpackPlugin({
        template: path.resolve(__dirname, "public", "index.html")
      }),
      new webpack.DefinePlugin({
        __MODE__: JSON.stringify(argv.mode || "development")
      }),
      isDev && new ReactRefreshWebpackPlugin()
    ].filter(Boolean),
    devtool: isDev ? "eval-cheap-module-source-map" : "source-map",
    devServer: {
      static: {
        directory: path.resolve(__dirname, "public")
      },
      hot: true,
      historyApiFallback: true,
      port: 3000
    }
  };
};
