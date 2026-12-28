import { Navigate, Route, Routes } from 'react-router-dom';

import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import BookDetail from './pages/BookDetail';
import Books from './pages/Books';
import BookFormPage from './pages/BookFormPage';
import Favorites from './pages/Favorites';
import Home from './pages/Home';
import Login from './pages/Login';
import NotFound from './pages/NotFound';
import Profile from './pages/Profile';
import Register from './pages/Register';
import Authors from './pages/Authors';
import AuthorFormPage from './pages/AuthorFormPage';

function App() {
    return (
        <Routes>
            <Route element={<Layout />}>
                <Route path="/" element={<Home />} />

                <Route path="/books" element={<Books />} />
                <Route path="/books/new" element={<ProtectedRoute requiredRole="admin"><BookFormPage /></ProtectedRoute>} />
                <Route path="/books/:id/edit" element={<ProtectedRoute requiredRole="admin"><BookFormPage /></ProtectedRoute>} />
                <Route path="/books/:id" element={<BookDetail />} />

                <Route path="/authors" element={<Authors />} />
                <Route path="/authors/new" element={<ProtectedRoute requiredRole="admin"><AuthorFormPage /></ProtectedRoute>} />
                <Route path="/authors/:id/edit" element={<ProtectedRoute requiredRole="admin"><AuthorFormPage /></ProtectedRoute>} />

                <Route path="/login" element={<Login />} />
                <Route path="/register" element={<Register />} />
                <Route
                    path="/favorites"
                    element={
                        <ProtectedRoute>
                            <Favorites />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/profile"
                    element={
                        <ProtectedRoute>
                            <Profile />
                        </ProtectedRoute>
                    }
                />
                <Route path="/404" element={<NotFound />} />
                <Route path="*" element={<Navigate to="/404" replace />} />
            </Route>
        </Routes>
    );
}

export default App;
