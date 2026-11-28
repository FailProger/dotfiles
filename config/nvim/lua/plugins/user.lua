return {
  "xiyaowong/transparent.nvim",
  lazy = false,
  specs = {
    {
      "AstroNvim/astroui",
      opts = {
        highlights = {
          init = {
            -- separators
            WinSeparator = { fg = "#3A3E47" },
            VertSplit = { fg = "#3A3E47" },
            NeoTreeWinSeparator = { fg = "#3A3E47" },
            NeoTreeVertSplit = { fg = "#3A3E47" },
            -- line number
            LineNr = { fg = "#5C6370" },
            FoldColumn = { fg = "#5C6370" },
            -- current cursor line
            CursorLine = { bg = "#202323" },
            NeoTreeCursorLine = { bg = "#202323", bold = true },
            -- hide items message
            NeoTreeMessage = { fg = "#4C4C4C", italic = true },
          },
        },
      },
    },
    {
      "nvim-neo-tree/neo-tree.nvim",
      opts = {
        source_selector = {
          -- remove separators between File / Bufs / Git
          separator = "",
          separator_active = "",
        },
      },
    },
  },
  config = function()
    vim.g.transparent_enabled = true

    require("transparent").setup {
      extra_groups = {
        -- floating windows
        "NormalFloat",
        "FloatBorder",
        "FloatTitle",
        "FloatFooter",
        "FloatShadow",
        "FloatShadowThrough",
        -- autocomplite / cmdline popups
        "Pmenu",
        "PmenuSbar",
        "PmenuThumb",
        -- tablines
        "TabLine",
        "TabLineFill",
        "TabLineSel",
        -- winbars and separators
        "WinBar",
        "WinBarNC",
        "WinSeparator",
        "VertSplit",
        -- other
        "Title",
        "Folded",
        "Terminal",
      },
      exclude_groups = { "CursorLine", "NeoTreeCursorLine" },
      on_clear = function()
        if package.loaded["heirline"] then require("astroui.status.heirline").refresh_colors() end
      end,
    }

    require("transparent").clear_prefix "NeoTree"

    -- colorize cursor line only in current tab
    local cursorline_group = vim.api.nvim_create_augroup("UserFocusCursorLine", { clear = true })
    vim.api.nvim_create_autocmd({ "WinEnter", "BufEnter" }, {
      group = cursorline_group,
      desc = "Show cursorline only in the focused window",
      callback = function() vim.wo.cursorline = true end,
    })
    vim.api.nvim_create_autocmd("WinLeave", {
      group = cursorline_group,
      desc = "Hide cursorline in unfocused windows",
      callback = function() vim.wo.cursorline = false end,
    })
    vim.wo.cursorline = true
  end,
}
