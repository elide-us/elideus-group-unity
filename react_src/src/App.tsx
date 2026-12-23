import { CssBaseline } from '@mui/material';
import { ThemeProvider } from '@mui/material/styles';

import { ElideusTheme } from './theme';
import { Walker } from './walker/Walker';

export function App() {
  return (
    <ThemeProvider theme={ElideusTheme}>
      <CssBaseline />
      <Walker />
    </ThemeProvider>
  );
}
