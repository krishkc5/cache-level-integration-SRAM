`timescale 1ns / 1ps

module memory_subsystem_top (
    input  wire                                      clk,
    input  wire                                      rst_n,
    input  wire                                      req_valid,
    input  wire                                      req_write,
    input  wire [sram_config_pkg::ADDR_WIDTH-1:0]    addr,
    input  wire [sram_config_pkg::DATA_WIDTH-1:0]    wdata,
    output wire                                      ready,
    output wire                                      resp_valid,
    output wire [sram_config_pkg::DATA_WIDTH-1:0]    rdata,

    output wire [31:0]                               total_accesses,
    output wire [31:0]                               total_reads,
    output wire [31:0]                               total_writes,
    output wire [31:0]                               cache_hits,
    output wire [31:0]                               cache_misses,
    output wire [31:0]                               read_hits,
    output wire [31:0]                               write_hits,
    output wire [31:0]                               read_misses,
    output wire [31:0]                               write_misses,
    output wire [63:0]                               cycle_count,
    output wire [63:0]                               stall_cycle_count,

    output wire [31:0]                               sram_read_count,
    output wire [31:0]                               sram_write_count,
    output wire [31:0]                               sram_idle_cycle_count,
    output wire [63:0]                               sram_dynamic_read_energy_aj,
    output wire [63:0]                               sram_dynamic_write_energy_aj,
    output wire [63:0]                               sram_leakage_energy_aj,
    output wire [63:0]                               sram_total_energy_aj,

    output wire [31:0]                               backing_read_count,
    output wire [31:0]                               backing_write_count,
    output wire [31:0]                               backing_idle_cycle_count
) ;

  wire                                   mem_req_valid;
  wire                                   mem_req_write;
  wire [sram_config_pkg::ADDR_WIDTH-1:0] mem_addr;
  wire [sram_config_pkg::DATA_WIDTH-1:0] mem_wdata;
  wire                                   mem_ready;
  wire                                   mem_resp_valid;
  wire [sram_config_pkg::DATA_WIDTH-1:0] mem_rdata;
  wire                                   mem_busy;

  direct_mapped_cache cache_i (
      .clk(clk),
      .rst_n(rst_n),
      .req_valid(req_valid),
      .req_write(req_write),
      .addr(addr),
      .wdata(wdata),
      .ready(ready),
      .resp_valid(resp_valid),
      .rdata(rdata),
      .mem_req_valid(mem_req_valid),
      .mem_req_write(mem_req_write),
      .mem_addr(mem_addr),
      .mem_wdata(mem_wdata),
      .mem_ready(mem_ready),
      .mem_resp_valid(mem_resp_valid),
      .mem_rdata(mem_rdata),
      .total_accesses(total_accesses),
      .total_reads(total_reads),
      .total_writes(total_writes),
      .cache_hits(cache_hits),
      .cache_misses(cache_misses),
      .read_hits(read_hits),
      .write_hits(write_hits),
      .read_misses(read_misses),
      .write_misses(write_misses),
      .cycle_count(cycle_count),
      .stall_cycle_count(stall_cycle_count),
      .sram_read_count(sram_read_count),
      .sram_write_count(sram_write_count),
      .sram_idle_cycle_count(sram_idle_cycle_count),
      .sram_dynamic_read_energy_aj(sram_dynamic_read_energy_aj),
      .sram_dynamic_write_energy_aj(sram_dynamic_write_energy_aj),
      .sram_leakage_energy_aj(sram_leakage_energy_aj),
      .sram_total_energy_aj(sram_total_energy_aj)
  );

  backing_memory_model backing_mem_i (
      .clk(clk),
      .rst_n(rst_n),
      .req_valid(mem_req_valid),
      .req_write(mem_req_write),
      .addr(mem_addr),
      .wdata(mem_wdata),
      .ready(mem_ready),
      .busy(mem_busy),
      .resp_valid(mem_resp_valid),
      .rdata(mem_rdata),
      .read_count(backing_read_count),
      .write_count(backing_write_count),
      .idle_cycle_count(backing_idle_cycle_count)
  );

endmodule
