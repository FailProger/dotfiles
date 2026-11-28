return {
  "AstroNvim/astrolsp",
  opts = {
    -- mappings to be set up on attaching of a language server
    mappings = {
      n = {
        ["<C-k>"] = { vim.lsp.buf.signature_help, desc = "Show signature help" },
      },
      i = {
        ["<C-k>"] = { vim.lsp.buf.signature_help, desc = "Show signature help" },
      },
    },
  },
}
