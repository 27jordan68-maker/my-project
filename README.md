# my-project
rm -rf gateway researcher editor
mkdir -p gateway/src/main/java/com/example/gateway gateway/src/main/resources
mkdir -p researcher/src/main/java/com/example/researcher researcher/src/main/resources
mkdir -p editor/src/main/java/com/example/editor editor/src/main/resources

cat << 'EOF' > .gitignore
.env
target/
*.jar
*.class
.idea/
EOF

cat << 'EOF' > .env.example
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://openai.com
EOF

cat << 'EOF' > docker-compose.yml
services:
  researcher:
    build: ./researcher
    container_name: ms_researcher_java
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY:-}
      - OPENAI_MODEL=${OPENAI_MODEL:-gpt-4o-mini}
      - OPENAI_BASE_URL=${OPENAI_BASE_URL:-https://openai.com}
    ports:
      - "8001:8001"

  editor:
    build: ./editor
    container_name: ms_editor_java
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY:-}
      - OPENAI_MODEL=${OPENAI_MODEL:-gpt-4o-mini}
      - OPENAI_BASE_URL=${OPENAI_BASE_URL:-https://openai.com}
    ports:
      - "8002:8002"

  gateway:
    build: ./gateway
    container_name: ms_gateway_java
    environment:
      - RESEARCHER_URL=http://researcher:8001
      - EDITOR_URL=http://editor:8002
    ports:
      - "8000:8000"
    depends_on:
      - researcher
      - editor
EOF

cat << 'EOF' > researcher/pom.xml
<project xmlns="http://apache.org"
         xmlns:xsi="http://w3.org"
         xsi:schemaLocation="http://apache.org https://apache.org">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.1</version>
  </parent>
  <groupId>com.example</groupId>
  <artifactId>researcher</artifactId>
  <version>1.0.0</version>
  <properties>
    <java.version>21</java.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
EOF

cat << 'EOF' > researcher/Dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /app
COPY pom.xml .
COPY src ./src
RUN mvn -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /app/target/*.jar app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
EOF

echo "server.port=8001" > researcher/src/main/resources/application.properties

cat << 'EOF' > researcher/src/main/java/com/example/researcher/ResearcherApplication.java
package com.example.researcher;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@SpringBootApplication
@RestController
public class ResearcherApplication {

    private static final Pattern WORD_PATTERN = Pattern.compile("[A-Za-zА-Яа-яЁё0-9-]{4,}");

    @Value("${OPENAI_API_KEY:}")
    private String apiKey;

    @Value("${OPENAI_MODEL:gpt-4o-mini}")
    private String model;

    @Value("${OPENAI_BASE_URL:https://openai.com}")
    private String baseUrl;

    public static void main(String[] args) {
        SpringApplication.run(ResearcherApplication.class, args);
    }
13:44
public record TaskRequest(String topic) {}

    private List<String> toolExtractKeywords(String text) {
        Set<String> unique = new LinkedHashSet<>();
        Matcher matcher = WORD_PATTERN.matcher(text.toLowerCase());
        while (matcher.find() && unique.size() < 6) {
            unique.add(matcher.group());
        }
        if (unique.isEmpty()) {
            return List.of("проект", "архитектура", "запуск");
        }
        return new ArrayList<>(unique);
    }

    private List<String> toolBuildFacts(String topic, List<String> keywords) {
        String joined = String.join(", ", keywords);
        return List.of(
            "Цель задачи: разобрать тему «" + topic + "» и выделить практические решения.",
            "Ключевые опорные понятия: " + joined + ".",
            "Базовый риск на старте: размытые требования и отсутствие проверки результата.",
            "Быстрая проверка гипотезы: собрать минимальный прототип и прогнать 2–3 сценария."
        );
    }

    @SuppressWarnings("unchecked")
    private String callLlm(String topic, List<String> facts) {
        String prompt = "Ты ИИ-агент исследователь. На основе темы и заметок составь краткую фактуру (4–6 пунктов на русском).\n"
            + "Тема: " + topic + "\nЗаметки:\n- " + String.join("\n- ", facts);
        String url = baseUrl.replaceAll("/+$", "") + "/chat/completions";
        RestClient client = RestClient.create();
        Map<String, Object> body = Map.of(
            "model", model,
            "messages", List.of(Map.of("role", "user", "content", prompt)),
            "temperature", 0.3
        );
        Map<String, Object> resp = client.post()
            .uri(url)
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + apiKey.trim())
            .contentType(MediaType.APPLICATION_JSON)
            .body(body)
            .retrieve()
            .body(Map.class);
        if (resp == null) {
            return null;
        }
        List<Map<String, Object>> choices = (List<Map<String, Object>>) resp.get("choices");
        if (choices == null || choices.isEmpty()) {
            return null;
        }
        Map<String, Object> message = (Map<String, Object>) choices.get(0).get("message");
        return message != null ? String.valueOf(message.get("content")).trim() : null;
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok", "service", "researcher", "agent", "enabled");
    }

    @PostMapping("/research")
    public Map<String, Object> research(@RequestBody TaskRequest req) {
        String topic = req.topic() == null ? "" : req.topic().trim();
        List<String> trace = new ArrayList<>();

        List<String> keywords = toolExtractKeywords(topic);
        trace.add("toolExtractKeywords -> " + keywords);

        List<String> facts = toolBuildFacts(topic, keywords);
        trace.add("toolBuildFacts -> собрано пунктов: " + facts.size());

        String mode = "local-agent";
        String summary = String.join("\n", facts.stream().map(f -> "- " + f).toList());
        if (apiKey != null && !apiKey.isBlank()) {
            try {
                String llmText = callLlm(topic, facts);
                if (llmText != null && !llmText.isBlank()) {
                    summary = llmText;
                    mode = "llm-agent (" + model + ")";
                    trace.add("callLlm -> получена расширенная фактура");
                }
            } catch (Exception ex) {
                trace.add("callLlm fallback -> " + ex.getMessage());
            }
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("agent", "researcher");
        result.put("mode", mode);
        result.put("topic", topic);
        result.put("keywords", keywords);
        result.put("notes", summary);
        result.put("trace", trace);
        return result;
    }
}
EOF
13:44
sed 's/<artifactId>researcher<\/artifactId>/<artifactId>editor<\/artifactId>/' researcher/pom.xml > editor/pom.xml
cp researcher/Dockerfile editor/Dockerfile
echo "server.port=8002" > editor/src/main/resources/application.properties

cat << 'EOF' > editor/src/main/java/com/example/editor/EditorApplication.java
package com.example.editor;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@SpringBootApplication
@RestController
public class EditorApplication {

    @Value("${OPENAI_API_KEY:}")
    private String apiKey;

    @Value("${OPENAI_MODEL:gpt-4o-mini}")
    private String model;

    @Value("${OPENAI_BASE_URL:https://openai.com}")
    private String baseUrl;

    public static void main(String[] args) {
        SpringApplication.run(EditorApplication.class, args);
    }

    public record EditRequest(String topic, String researchNotes, List<String> keywords) {}

    private Map<String, Object> toolQualityCheck(String text) {
        long linesCount = text.lines().map(String::trim).filter(s -> !s.isEmpty()).count();
        boolean hasStructure = linesCount >= 3;
        return Map.of(
            "linesCount", linesCount,
            "hasStructure", hasStructure,
            "verdict", hasStructure ? "готово к выдаче" : "нужно дополнить"
        );
    }
