.libPaths("~/Rlibs")

library(dplyr)
library(tidyr)
library(ggplot2)

# ---- 1. Read input CSVs ----
rag4c <- read.csv("../evaluation/results/synthetic/rag4c_syn.csv", stringsAsFactors = FALSE)
graphrag <- read.csv("../evaluation/results/default-clustering/graphrag_syn.csv", stringsAsFactors = FALSE)

rag4c$Method <- "RAG4C"
graphrag$Method <- "GraphRAG"

all_data <- bind_rows(rag4c, graphrag)

# ---- 2. Prepare plotting data ----
plot_data <- all_data %>%
  filter(Dataset != "Macro-Avg") %>%
  mutate(DatasetNum = as.numeric(gsub("ds", "", Dataset))) %>%
  pivot_longer(
    cols = c(Precision, Recall, F1.score),
    names_to = "Metric",
    values_to = "Score"
  ) %>%
  mutate(
    Metric = recode(
      Metric,
      "Precision" = "Precision",
      "Recall" = "Recall",
      "F1.score" = "F1-score"
    )
  )

# ---- 3. Single combined plot ----
p <- ggplot(
  plot_data,
  aes(x = DatasetNum, y = Score, color = Method, shape = Method)
) +
  geom_line(aes(linetype = Metric), linewidth = 0.9) +
  geom_point(size = 2.3) +
  scale_x_continuous(breaks = 1:7) +
  scale_y_continuous(limits = c(0, 1), breaks = seq(0, 1, 0.1)) +
  labs(
    x = "Dataset (DS index)",
    y = "Score",
    color = "Method",
    shape = "Method",
    linetype = "Metric"
  ) +
  theme_minimal(base_size = 11) +
  theme(
    panel.grid.minor = element_blank(),

    # legend INSIDE plot
    legend.position = c(0.02, 0.98),   # top-left; adjust if you want
    legend.justification = c("left", "top"),
    legend.background = element_rect(fill = "white", color = "gray85"),
    legend.box.background = element_blank(),
    legend.title = element_text(size = 9),
    legend.text  = element_text(size = 8),

    # tighter margins
    plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
  )

# ---- 4. Show plot ----
print(p)

# ---- 5. Save to files (cropped)
ggsave("synonym_grouping_rag4c_vs_graphrag.png",
       p, width = 7.5, height = 3.5, dpi = 300, device = "png")

ggsave("synonym_grouping_rag4c_vs_graphrag.pdf",
       p, width = 7.5, height = 3.5, device = "pdf")
