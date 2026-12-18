import { CssBaseline, Typography } from '@mui/material';
import { ThemeProvider } from '@mui/material/styles';

import { theme } from './theme';

export function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Typography component="h1" variant="h4">
        Under Construction
      </Typography>
    </ThemeProvider>
  );
}
