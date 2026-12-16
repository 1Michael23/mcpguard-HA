// The MCP Guard logo as an icon set, so the sidebar, panel and entities can use
// "mcpguard:logo". Shield and hub from Material Design Icons (Apache-2.0).
(() => {
  const icons = {
    logo: "M12 1 21 5V11C21 16.55 17.16 21.74 12 23C6.84 21.74 3 16.55 3 11V5ZM10.13 14.52 10.86 13.59C11.58 14 12.42 14 13.14 13.59L13.87 14.52C13.66 14.78 13.56 15.1 13.56 15.46C13.56 16.34 14.24 17.02 15.12 17.02C16 17.02 16.68 16.34 16.68 15.46C16.68 14.58 16 13.9 15.12 13.9C14.91 13.9 14.7 13.95 14.5 14.06L13.77 13.12C14.24 12.6 14.44 11.87 14.34 11.2L15.38 10.83C15.64 11.25 16.11 11.56 16.68 11.56C17.56 11.56 18.24 10.88 18.24 10C18.24 9.12 17.56 8.44 16.68 8.44C15.8 8.44 15.12 9.12 15.12 10V10.1L14.08 10.47C13.77 9.84 13.14 9.38 12.42 9.27V8.13C13.04 7.97 13.56 7.35 13.56 6.62C13.56 5.74 12.88 5.06 12 5.06C11.12 5.06 10.44 5.74 10.44 6.62C10.44 7.35 10.96 7.97 11.58 8.13V9.27C10.86 9.38 10.23 9.84 9.92 10.47L8.88 10.1V10C8.88 9.12 8.2 8.44 7.32 8.44C6.44 8.44 5.76 9.12 5.76 10C5.76 10.88 6.44 11.56 7.32 11.56C7.89 11.56 8.36 11.25 8.62 10.83L9.66 11.2C9.56 11.87 9.76 12.6 10.23 13.12L9.5 14.06C9.3 13.95 9.09 13.9 8.88 13.9C8 13.9 7.32 14.58 7.32 15.46C7.32 16.34 8 17.02 8.88 17.02C9.76 17.02 10.44 16.34 10.44 15.46C10.44 15.1 10.34 14.78 10.13 14.52Z",
  };
  const getIcon = async (name) => (icons[name] ? { path: icons[name] } : undefined);
  const getIconList = async () => Object.keys(icons).map((name) => ({ name }));
  window.customIcons = window.customIcons || {};
  window.customIcons.mcpguard = { getIcon, getIconList };
  window.customIconsets = window.customIconsets || {};
  window.customIconsets.mcpguard = getIcon;
})();
