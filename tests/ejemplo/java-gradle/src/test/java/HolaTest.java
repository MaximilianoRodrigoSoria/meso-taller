import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class HolaTest {
    @Test
    void saluda() {
        assertEquals("hola ana", Hola.saludar("ana"));
    }
}
