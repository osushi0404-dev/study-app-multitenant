import React, { Suspense, useState } from 'react';
import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import {
  AppBar,
  Toolbar,
  Typography,
  IconButton,
  Drawer,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Box,
  Avatar,
  Menu,
  MenuItem,
  useMediaQuery,
  useTheme as useMUITheme,
} from '@mui/material';
import {
  Menu as MenuIcon,
  Dashboard,
  Quiz,
  BarChart,
  Settings,
  Logout,
  DarkMode,
  LightMode,
  AccountCircle,
  Speed,
  People,
  School,
  Group,
} from '@mui/icons-material';
import { MEMBER_MANAGEMENT_PATH } from '../constants/routes';

import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { AccessibilityToggleButton } from './AccessibilityProvider';
import PageLoading from './PageLoading';
import RouteErrorBoundary from './RouteErrorBoundary';

const drawerWidth = 240;

const Layout: React.FC = () => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);

  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout } = useAuth();
  const { darkMode, toggleDarkMode } = useTheme();
  const muiTheme = useMUITheme();
  const isMobile = useMediaQuery(muiTheme.breakpoints.down('md'));

  const handleDrawerToggle = () => {
    setMobileOpen(!mobileOpen);
  };

  const handleProfileMenuOpen = (event: React.MouseEvent<HTMLElement>) => {
    setAnchorEl(event.currentTarget);
  };

  const handleProfileMenuClose = () => {
    setAnchorEl(null);
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
    handleProfileMenuClose();
  };

  const isOrgAdmin = user?.role === 'admin';

  const menuItems = [
    { text: 'ダッシュボード', icon: <Dashboard />, path: '/dashboard' },
    // I102: 問題管理は組織管理者(role==='admin')限定。非admin にはメニューを出さない
    // （route ガード OrgAdminRoute と多層防御・デッドリンク回避）。
    ...(isOrgAdmin ? [
      { text: '問題管理', icon: <Quiz />, path: '/quiz-management' },
      { text: '科目管理', icon: <School />, path: '/subject-management' },
    ] : []),
    // I620: メンバーの画面は、メンバーの一覧を見られる管理者だけ（人を迎えられる組織の管理者と、見るだけの公式の組織の
    // 管理者）。判定は裏側（API の権限と同じ can_view_members・I636・I734）。見るだけの管理者には
    // 「メンバー一覧」、管理できる管理者には「メンバー管理」と出す（I737 F9）
    ...(user?.can_view_members ? [
      { text: user.can_manage_members ? 'メンバー管理' : 'メンバー一覧', icon: <Group />, path: MEMBER_MANAGEMENT_PATH },
    ] : []),
    { text: '学習統計', icon: <BarChart />, path: '/statistics' },
    { text: '設定', icon: <Settings />, path: '/settings' },
    ...(user?.is_staff ? [
      { text: '監視', icon: <Speed />, path: '/monitoring' },
      { text: 'ユーザー管理', icon: <People />, path: '/admin/users' },
    ] : []),
  ];

  const drawer = (
    <Box>
      <Toolbar>
        <Typography variant="h6" noWrap component="div">
          学習アプリ
        </Typography>
      </Toolbar>
      <List>
        {menuItems.map((item) => (
          <ListItem key={item.text} disablePadding>
            <ListItemButton
              selected={location.pathname === item.path}
              onClick={() => {
                navigate(item.path);
                if (isMobile) {
                  setMobileOpen(false);
                }
              }}
            >
              <ListItemIcon>{item.icon}</ListItemIcon>
              <ListItemText primary={item.text} />
            </ListItemButton>
          </ListItem>
        ))}
      </List>
    </Box>
  );

  return (
    <Box sx={{ display: 'flex' }}>
      <AppBar
        position="fixed"
        sx={{
          width: { md: `calc(100% - ${drawerWidth}px)` },
          ml: { md: `${drawerWidth}px` },
        }}
      >
        <Toolbar>
          <IconButton
            color="inherit"
            aria-label="open drawer"
            edge="start"
            onClick={handleDrawerToggle}
            sx={{ mr: 2, display: { md: 'none' } }}
          >
            <MenuIcon />
          </IconButton>

          <Typography variant="h6" noWrap component="div" sx={{ flexGrow: 1 }}>
            {menuItems.find(item => item.path === location.pathname)?.text || '学習アプリ'}
          </Typography>

          {/* アクセシビリティ設定は上のバーに置く（浮いた丸いボタンは画面の中身に重なるため・I487） */}
          <AccessibilityToggleButton />

          <IconButton color="inherit" onClick={toggleDarkMode}>
            {darkMode ? <LightMode /> : <DarkMode />}
          </IconButton>

          <IconButton
            size="large"
            edge="end"
            aria-label="account of current user"
            aria-haspopup="true"
            onClick={handleProfileMenuOpen}
            color="inherit"
            data-testid="user-menu-button"
          >
            <Avatar sx={{ width: 32, height: 32 }}>
              <AccountCircle />
            </Avatar>
          </IconButton>
        </Toolbar>
      </AppBar>

      <Menu
        anchorEl={anchorEl}
        anchorOrigin={{
          vertical: 'top',
          horizontal: 'right',
        }}
        keepMounted
        transformOrigin={{
          vertical: 'top',
          horizontal: 'right',
        }}
        open={Boolean(anchorEl)}
        onClose={handleProfileMenuClose}
      >
        <MenuItem disabled>
          <Typography variant="body2" color="text.secondary">
            {user?.email}
          </Typography>
        </MenuItem>
        <MenuItem onClick={() => { navigate('/settings'); handleProfileMenuClose(); }}>
          <ListItemIcon><Settings fontSize="small" /></ListItemIcon>
          設定
        </MenuItem>
        <MenuItem onClick={handleLogout} data-testid="logout-button">
          <ListItemIcon><Logout fontSize="small" /></ListItemIcon>
          ログアウト
        </MenuItem>
      </Menu>

      <Box
        component="nav"
        sx={{ width: { md: drawerWidth }, flexShrink: { md: 0 } }}
      >
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={handleDrawerToggle}
          ModalProps={{
            keepMounted: true,
          }}
          sx={{
            display: { xs: 'block', md: 'none' },
            '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth },
          }}
        >
          {drawer}
        </Drawer>
        <Drawer
          variant="permanent"
          sx={{
            display: { xs: 'none', md: 'block' },
            '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth },
          }}
          open
        >
          {drawer}
        </Drawer>
      </Box>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          // 横並び（flex）の子は既定で中身より狭くなれない。グラフの canvas が広い幅のまま残ると、
          // 画面を狭くしても main が縮まず横にはみ出す（I487）
          minWidth: 0,
          p: 3,
          width: { md: `calc(100% - ${drawerWidth}px)` },
          mt: 8,
        }}
      >
        {/* 画面を読み込む間・読み込めなかったときも、上のバーと左のメニューは残す（I693） */}
        <RouteErrorBoundary resetKey={location.pathname}>
          <Suspense fallback={<PageLoading />}>
            <Outlet />
          </Suspense>
        </RouteErrorBoundary>
      </Box>
    </Box>
  );
};

export default Layout;
