package com.horsecoder.common.whuTalent.core.where;

import com.horsecoder.common.whuTalent.core.service.where.WherePriorService;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** Readiness only. All Where business execution enters through the scaffold Flow controller. */
@RestController
public class WhereProviderHealthController {
    private final WherePriorService service;
    public WhereProviderHealthController(WherePriorService service) { this.service = service; }
    @GetMapping("/api/where-prior/health") public Map<String, Object> health() { return service.health(); }
}
