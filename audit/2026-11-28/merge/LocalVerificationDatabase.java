import ch.vorburger.mariadb4j.DB;
import ch.vorburger.mariadb4j.DBConfigurationBuilder;
import java.sql.Connection;
import java.sql.DriverManager;
public class LocalVerificationDatabase {
    public static void main(String[] args) throws Exception {
        DBConfigurationBuilder config = DBConfigurationBuilder.newBuilder();
        config.setPort(40846);
        config.setBaseDir("F:/Agent_LAB/audit/2026-11-28/merge/local-db/bin");
        config.setDataDir("F:/Agent_LAB/audit/2026-11-28/merge/local-db/data");
        DB db = DB.newEmbeddedDB(config.build());
        db.start();
        db.createDB("where_engineering_verify");
        try (Connection c = DriverManager.getConnection("jdbc:mysql://127.0.0.1:40846/where_engineering_verify?useSSL=false&serverTimezone=UTC", "root", "")) {
            System.out.println("VERIFICATION_DATABASE_READY " + c.getMetaData().getDatabaseProductVersion());
        }
        Runtime.getRuntime().addShutdownHook(new Thread(() -> { try { db.stop(); } catch (Exception e) { } }));
        Thread.currentThread().join();
    }
}
