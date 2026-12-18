return {
  "AstroNvim/astrocore",
  opts = {
    options = {
      opt = {
        -- default indentation: 4 spaces
        expandtab = true,
        tabstop = 4,
        shiftwidth = 4,
        softtabstop = 4,
      },
    },
    autocmds = {
      -- restore beam cursor after close nvim
      cursor_restore = {
        {
          event = { "VimLeave", "VimSuspend" },
          pattern = "*",
          desc = "Change back cursor after close vim",
          callback = function()
            vim.o.guicursor = "a:ver25-blinkon0"
          end,
        },
      },
      filetype_indent = {
        {
          event = "FileType",
          pattern = {
            "html",
            "css",
            "scss",
            "less",
            "javascript",
            "javascriptreact",
            "typescript",
            "typescriptreact",
            "vue",
            "svelte",
            "astro",
            "json",
            "jsonc",
          },
          desc = "Use 2-space indentation for web development filetypes",
          callback = function()
            vim.opt_local.expandtab = true
            vim.opt_local.tabstop = 2
            vim.opt_local.shiftwidth = 2
            vim.opt_local.softtabstop = 2
          end,
        },
        {
          event = "FileType",
          pattern = { "c", "cpp" },
          desc = "Use tabs with width 8 for C/C++ filetypes",
          callback = function()
            vim.opt_local.expandtab = false
            vim.opt_local.tabstop = 8
            vim.opt_local.shiftwidth = 8
            vim.opt_local.softtabstop = 8
          end,
        },
      },
    },
    -- NOTE: keycodes follow the casing in the vimdocs. For example, `<Leader>` must be capitalized
    mappings = {
      n = {
        -- line movement
        H = { "^", desc = "Move to beginning of line" },
        L = { "$", desc = "Move to end of line" },

        -- disable default binds
        J = { "<Nop>" },
      },
      v = {
        -- line movement
        H = { "^", desc = "Move to beginning of line" },
        L = { "$", desc = "Move to end of line" },

        -- disable default binds
        J = { "<Nop>" },
      },
      o = {
        -- line movement
        H = { "^", desc = "Move to beginning of line" },
        L = { "$", desc = "Move to end of line" },

        -- disable default binds
        J = { "<Nop>" },
      },
    },
  },
}
