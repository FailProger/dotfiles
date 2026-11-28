return {
  "AstroNvim/astrocore",
  opts = {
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
