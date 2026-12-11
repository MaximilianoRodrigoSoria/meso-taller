import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PostgresTest {

    @Test
    void consulta_uno_contra_postgres_del_taller() throws Exception {
        try (PostgreSQLContainer<?> pg = new PostgreSQLContainer<>("postgres:15-alpine")) {
            pg.start();
            try (Connection conexion = DriverManager.getConnection(
                    pg.getJdbcUrl(), pg.getUsername(), pg.getPassword());
                 Statement sentencia = conexion.createStatement();
                 ResultSet fila = sentencia.executeQuery("select 1")) {
                fila.next();
                assertEquals(1, fila.getInt(1));
            }
        }
    }
}
