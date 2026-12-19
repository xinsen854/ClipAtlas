import type { ThemeConfig } from 'antd'

export const theme: ThemeConfig = {
  token: {
    colorInfoBg: '#eff7f5', colorInfoBorder: '#d1e7df', colorInfoText: '#17675c',
    colorPrimaryBg: '#e7f4ed', colorPrimaryBgHover: '#d5efdf', colorPrimaryBorder: '#87c4ae',
    colorPrimary: '#307a6b', colorInfo: '#307a6b', colorSuccess: '#218166',
    colorBgLayout: '#f6f7f5', colorText: '#273d3c', colorTextSecondary: '#637a78',
    colorBorder: '#d3dddb', colorBorderSecondary: '#e3e9e7',
    fontFamily: '"Segoe UI", "Microsoft YaHei UI", "PingFang SC", sans-serif',
    fontSize: 14, borderRadius: 8, borderRadiusLG: 14, controlHeight: 36,
    boxShadowTertiary: '0 2px 6px rgba(21,43,47,.035)',
  },
  components: {
    Menu: {
      itemBg: 'transparent', itemColor: '#506664',
      itemSelectedBg: '#e2f1ea', itemSelectedColor: '#215f52',
      itemHoverBg: '#f0f5f1', itemHeight: 44, itemMarginBlock: 5,
      iconSize: 17, iconMarginInlineEnd: 13,
    },
    Button: { primaryShadow: 'none', defaultShadow: 'none', fontWeight: 500 },
    Card: { headerFontSize: 16, headerHeight: 54, bodyPadding: 21 },
    Table: { headerBg: '#f4f7f6', headerColor: '#546a6a', cellPaddingBlock: 13 },
    Layout: { siderBg: '#fffefa', headerBg: '#fff' },
  },
}
