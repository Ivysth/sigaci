-- SIGACI · Esquema MySQL (derivado del MER del Componente 3)
CREATE TABLE IF NOT EXISTS departamentos (
  id_departamento INT AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(60) NOT NULL UNIQUE,
  descripcion VARCHAR(200) NULL,
  responsable VARCHAR(80) NULL,
  telefono VARCHAR(20) NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS categorias (
  id_categoria INT AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(50) NOT NULL UNIQUE,
  descripcion VARCHAR(150) NULL,
  dias_sla INT NOT NULL DEFAULT 5,
  id_departamento INT NOT NULL,
  FOREIGN KEY (id_departamento) REFERENCES departamentos(id_departamento)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS usuarios (
  id_usuario INT AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(80) NOT NULL,
  correo VARCHAR(100) NOT NULL UNIQUE,
  cedula VARCHAR(20) NULL UNIQUE,
  telefono VARCHAR(20) NULL,
  password VARCHAR(255) NOT NULL,
  rol ENUM('ciudadano','funcionario','administrador','alcaldia') NOT NULL,
  id_departamento INT NULL,
  activo TINYINT(1) NOT NULL DEFAULT 1,
  fecha_registro DATETIME NOT NULL,
  FOREIGN KEY (id_departamento) REFERENCES departamentos(id_departamento)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS incidencias (
  id_incidencia INT AUTO_INCREMENT PRIMARY KEY,
  folio VARCHAR(20) NULL UNIQUE,
  fecha_registro DATETIME NOT NULL,
  descripcion TEXT NOT NULL,
  estado ENUM('Pendiente','En proceso','Resuelta','Cerrada') NOT NULL DEFAULT 'Pendiente',
  prioridad ENUM('Baja','Media','Alta','Crítica') NOT NULL DEFAULT 'Media',
  ubicacion VARCHAR(150) NOT NULL,
  latitud DECIMAL(9,6) NULL,
  longitud DECIMAL(9,6) NULL,
  foto VARCHAR(255) NULL,
  id_categoria INT NOT NULL,
  id_departamento INT NOT NULL,
  id_usuario INT NOT NULL,
  INDEX idx_estado (estado),
  FOREIGN KEY (id_categoria) REFERENCES categorias(id_categoria),
  FOREIGN KEY (id_departamento) REFERENCES departamentos(id_departamento),
  FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS historial (
  id_historial INT AUTO_INCREMENT PRIMARY KEY,
  id_incidencia INT NOT NULL,
  fecha DATETIME NOT NULL,
  estado VARCHAR(20) NOT NULL,
  comentario VARCHAR(200) NULL,
  evidencia VARCHAR(255) NULL,
  id_usuario INT NULL,
  FOREIGN KEY (id_incidencia) REFERENCES incidencias(id_incidencia),
  FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS notificaciones (
  id_notificacion INT AUTO_INCREMENT PRIMARY KEY,
  id_usuario INT NOT NULL,
  fecha DATETIME NOT NULL,
  mensaje VARCHAR(255) NOT NULL,
  leida TINYINT(1) NOT NULL DEFAULT 0,
  FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS intentos_login (
  id_intento INT AUTO_INCREMENT PRIMARY KEY,
  correo VARCHAR(100) NOT NULL,
  fecha DATETIME NOT NULL,
  INDEX idx_intentos (correo, fecha)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
