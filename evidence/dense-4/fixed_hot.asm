
bench-fixed:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

000000000040d590 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)>:
  40d590:	f3 0f 1e fa          	endbr64
  40d594:	55                   	push   rbp
  40d595:	49 89 f9             	mov    r9,rdi
  40d598:	49 89 d3             	mov    r11,rdx
  40d59b:	49 8b 41 18          	mov    rax,QWORD PTR [r9+0x18]
  40d59f:	49 8b 51 08          	mov    rdx,QWORD PTR [r9+0x8]
  40d5a3:	48 89 e5             	mov    rbp,rsp
  40d5a6:	41 57                	push   r15
  40d5a8:	41 56                	push   r14
  40d5aa:	41 55                	push   r13
  40d5ac:	41 54                	push   r12
  40d5ae:	45 8b 61 20          	mov    r12d,DWORD PTR [r9+0x20]
  40d5b2:	53                   	push   rbx
  40d5b3:	48 8b 3f             	mov    rdi,QWORD PTR [rdi]
  40d5b6:	89 cb                	mov    ebx,ecx
  40d5b8:	49 8b 49 10          	mov    rcx,QWORD PTR [r9+0x10]
  40d5bc:	48 39 fe             	cmp    rsi,rdi
  40d5bf:	0f 86 3e 02 00 00    	jbe    40d803 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x273>
  40d5c5:	49 89 f2             	mov    r10,rsi
  40d5c8:	44 0f b7 2f          	movzx  r13d,WORD PTR [rdi]
  40d5cc:	44 0f b7 3a          	movzx  r15d,WORD PTR [rdx]
  40d5d0:	45 89 e0             	mov    r8d,r12d
  40d5d3:	41 0f b6 f5          	movzx  esi,r13b
  40d5d7:	4d 8b 34 f3          	mov    r14,QWORD PTR [r11+rsi*8]
  40d5db:	4c 89 f6             	mov    rsi,r14
  40d5de:	48 c1 ee 20          	shr    rsi,0x20
  40d5e2:	f7 c6 00 00 00 01    	test   esi,0x1000000
  40d5e8:	75 23                	jne    40d60d <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x7d>
  40d5ea:	45 0f b7 c7          	movzx  r8d,r15w
  40d5ee:	41 c1 ed 08          	shr    r13d,0x8
  40d5f2:	41 c1 e0 08          	shl    r8d,0x8
  40d5f6:	45 09 e8             	or     r8d,r13d
  40d5f9:	45 21 f0             	and    r8d,r14d
  40d5fc:	45 8d 68 20          	lea    r13d,[r8+0x20]
  40d600:	41 89 f0             	mov    r8d,esi
  40d603:	41 81 e0 00 00 00 80 	and    r8d,0x80000000
  40d60a:	45 09 e8             	or     r8d,r13d
  40d60d:	44 39 c3             	cmp    ebx,r8d
  40d610:	0f 82 ea 01 00 00    	jb     40d800 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x270>
  40d616:	c5 fa 6f 01          	vmovdqu xmm0,XMMWORD PTR [rcx]
  40d61a:	49 89 f4             	mov    r12,rsi
  40d61d:	41 89 f5             	mov    r13d,esi
  40d620:	c1 ee 10             	shr    esi,0x10
  40d623:	41 83 e4 0f          	and    r12d,0xf
  40d627:	83 e6 03             	and    esi,0x3
  40d62a:	41 c1 ed 08          	shr    r13d,0x8
  40d62e:	c5 fa 7f 00          	vmovdqu XMMWORD PTR [rax],xmm0
  40d632:	4c 01 e1             	add    rcx,r12
  40d635:	4c 01 e0             	add    rax,r12
  40d638:	45 89 c4             	mov    r12d,r8d
  40d63b:	49 f7 dc             	neg    r12
  40d63e:	48 01 f2             	add    rdx,rsi
  40d641:	41 83 e5 7f          	and    r13d,0x7f
  40d645:	c4 a1 7e 6f 0c 20    	vmovdqu ymm1,YMMWORD PTR [rax+r12*1]
  40d64b:	c5 fe 7f 08          	vmovdqu YMMWORD PTR [rax],ymm1
  40d64f:	44 0f b7 7f 02       	movzx  r15d,WORD PTR [rdi+0x2]
  40d654:	4c 01 e8             	add    rax,r13
  40d657:	44 0f b7 2a          	movzx  r13d,WORD PTR [rdx]
  40d65b:	41 0f b6 f7          	movzx  esi,r15b
  40d65f:	4d 8b 34 f3          	mov    r14,QWORD PTR [r11+rsi*8]
  40d663:	4c 89 f6             	mov    rsi,r14
  40d666:	48 c1 ee 20          	shr    rsi,0x20
  40d66a:	f7 c6 00 00 00 01    	test   esi,0x1000000
  40d670:	75 31                	jne    40d6a3 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x113>
  40d672:	41 c1 e5 08          	shl    r13d,0x8
  40d676:	41 c1 ef 08          	shr    r15d,0x8
  40d67a:	41 89 f4             	mov    r12d,esi
  40d67d:	45 09 fd             	or     r13d,r15d
  40d680:	41 81 e4 00 00 00 80 	and    r12d,0x80000000
  40d687:	45 21 f5             	and    r13d,r14d
  40d68a:	41 83 c5 20          	add    r13d,0x20
  40d68e:	45 09 e5             	or     r13d,r12d
  40d691:	44 39 eb             	cmp    ebx,r13d
  40d694:	0f 82 8e 01 00 00    	jb     40d828 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x298>
  40d69a:	45 89 ec             	mov    r12d,r13d
  40d69d:	45 89 e8             	mov    r8d,r13d
  40d6a0:	49 f7 dc             	neg    r12
  40d6a3:	c5 fa 6f 11          	vmovdqu xmm2,XMMWORD PTR [rcx]
  40d6a7:	49 89 f5             	mov    r13,rsi
  40d6aa:	41 83 e5 0f          	and    r13d,0xf
  40d6ae:	c5 fa 7f 10          	vmovdqu XMMWORD PTR [rax],xmm2
  40d6b2:	4c 01 e8             	add    rax,r13
  40d6b5:	4c 01 e9             	add    rcx,r13
  40d6b8:	c4 a1 7e 6f 1c 20    	vmovdqu ymm3,YMMWORD PTR [rax+r12*1]
  40d6be:	41 89 f4             	mov    r12d,esi
  40d6c1:	c1 ee 10             	shr    esi,0x10
  40d6c4:	83 e6 03             	and    esi,0x3
  40d6c7:	41 c1 ec 08          	shr    r12d,0x8
  40d6cb:	c5 fe 7f 18          	vmovdqu YMMWORD PTR [rax],ymm3
  40d6cf:	44 0f b7 6f 04       	movzx  r13d,WORD PTR [rdi+0x4]
  40d6d4:	48 01 f2             	add    rdx,rsi
  40d6d7:	41 83 e4 7f          	and    r12d,0x7f
  40d6db:	4c 01 e0             	add    rax,r12
  40d6de:	44 0f b7 3a          	movzx  r15d,WORD PTR [rdx]
  40d6e2:	45 89 c4             	mov    r12d,r8d
  40d6e5:	41 0f b6 f5          	movzx  esi,r13b
  40d6e9:	4d 8b 34 f3          	mov    r14,QWORD PTR [r11+rsi*8]
  40d6ed:	4c 89 f6             	mov    rsi,r14
  40d6f0:	48 c1 ee 20          	shr    rsi,0x20
  40d6f4:	f7 c6 00 00 00 01    	test   esi,0x1000000
  40d6fa:	75 24                	jne    40d720 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x190>
  40d6fc:	45 0f b7 e7          	movzx  r12d,r15w
  40d700:	41 c1 ed 08          	shr    r13d,0x8
  40d704:	41 c1 e4 08          	shl    r12d,0x8
  40d708:	45 09 ec             	or     r12d,r13d
  40d70b:	45 21 f4             	and    r12d,r14d
  40d70e:	45 8d 6c 24 20       	lea    r13d,[r12+0x20]
  40d713:	41 89 f4             	mov    r12d,esi
  40d716:	41 81 e4 00 00 00 80 	and    r12d,0x80000000
  40d71d:	45 09 ec             	or     r12d,r13d
  40d720:	44 39 e3             	cmp    ebx,r12d
  40d723:	0f 82 0f 01 00 00    	jb     40d838 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x2a8>
  40d729:	c5 fa 6f 21          	vmovdqu xmm4,XMMWORD PTR [rcx]
  40d72d:	49 89 f0             	mov    r8,rsi
  40d730:	41 89 f5             	mov    r13d,esi
  40d733:	c1 ee 10             	shr    esi,0x10
  40d736:	41 83 e0 0f          	and    r8d,0xf
  40d73a:	83 e6 03             	and    esi,0x3
  40d73d:	41 c1 ed 08          	shr    r13d,0x8
  40d741:	c5 fa 7f 20          	vmovdqu XMMWORD PTR [rax],xmm4
  40d745:	4c 01 c1             	add    rcx,r8
  40d748:	4c 01 c0             	add    rax,r8
  40d74b:	45 89 e0             	mov    r8d,r12d
  40d74e:	49 f7 d8             	neg    r8
  40d751:	48 01 f2             	add    rdx,rsi
  40d754:	41 83 e5 7f          	and    r13d,0x7f
  40d758:	c4 a1 7e 6f 2c 00    	vmovdqu ymm5,YMMWORD PTR [rax+r8*1]
  40d75e:	c5 fe 7f 28          	vmovdqu YMMWORD PTR [rax],ymm5
  40d762:	44 0f b7 7f 06       	movzx  r15d,WORD PTR [rdi+0x6]
  40d767:	4c 01 e8             	add    rax,r13
  40d76a:	44 0f b7 2a          	movzx  r13d,WORD PTR [rdx]
  40d76e:	41 0f b6 f7          	movzx  esi,r15b
  40d772:	4d 8b 34 f3          	mov    r14,QWORD PTR [r11+rsi*8]
  40d776:	4c 89 f6             	mov    rsi,r14
  40d779:	48 c1 ee 20          	shr    rsi,0x20
  40d77d:	f7 c6 00 00 00 01    	test   esi,0x1000000
  40d783:	75 31                	jne    40d7b6 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x226>
  40d785:	41 c1 e5 08          	shl    r13d,0x8
  40d789:	41 c1 ef 08          	shr    r15d,0x8
  40d78d:	41 89 f0             	mov    r8d,esi
  40d790:	45 09 fd             	or     r13d,r15d
  40d793:	41 81 e0 00 00 00 80 	and    r8d,0x80000000
  40d79a:	45 21 f5             	and    r13d,r14d
  40d79d:	41 83 c5 20          	add    r13d,0x20
  40d7a1:	45 09 c5             	or     r13d,r8d
  40d7a4:	44 39 eb             	cmp    ebx,r13d
  40d7a7:	0f 82 9b 00 00 00    	jb     40d848 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x2b8>
  40d7ad:	45 89 e8             	mov    r8d,r13d
  40d7b0:	45 89 ec             	mov    r12d,r13d
  40d7b3:	49 f7 d8             	neg    r8
  40d7b6:	c5 fa 6f 31          	vmovdqu xmm6,XMMWORD PTR [rcx]
  40d7ba:	49 89 f5             	mov    r13,rsi
  40d7bd:	48 83 c7 08          	add    rdi,0x8
  40d7c1:	41 83 e5 0f          	and    r13d,0xf
  40d7c5:	c5 fa 7f 30          	vmovdqu XMMWORD PTR [rax],xmm6
  40d7c9:	4c 01 e8             	add    rax,r13
  40d7cc:	4c 01 e9             	add    rcx,r13
  40d7cf:	c4 a1 7e 6f 3c 00    	vmovdqu ymm7,YMMWORD PTR [rax+r8*1]
  40d7d5:	41 89 f0             	mov    r8d,esi
  40d7d8:	c1 ee 10             	shr    esi,0x10
  40d7db:	41 c1 e8 08          	shr    r8d,0x8
  40d7df:	83 e6 03             	and    esi,0x3
  40d7e2:	41 83 e0 7f          	and    r8d,0x7f
  40d7e6:	c5 fe 7f 38          	vmovdqu YMMWORD PTR [rax],ymm7
  40d7ea:	48 01 f2             	add    rdx,rsi
  40d7ed:	4c 01 c0             	add    rax,r8
  40d7f0:	49 39 fa             	cmp    r10,rdi
  40d7f3:	0f 87 cf fd ff ff    	ja     40d5c8 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x38>
  40d7f9:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40d800:	c5 f8 77             	vzeroupper
  40d803:	5b                   	pop    rbx
  40d804:	45 89 61 20          	mov    DWORD PTR [r9+0x20],r12d
  40d808:	49 89 39             	mov    QWORD PTR [r9],rdi
  40d80b:	41 5c                	pop    r12
  40d80d:	49 89 51 08          	mov    QWORD PTR [r9+0x8],rdx
  40d811:	41 5d                	pop    r13
  40d813:	49 89 49 10          	mov    QWORD PTR [r9+0x10],rcx
  40d817:	41 5e                	pop    r14
  40d819:	49 89 41 18          	mov    QWORD PTR [r9+0x18],rax
  40d81d:	41 5f                	pop    r15
  40d81f:	5d                   	pop    rbp
  40d820:	c3                   	ret
  40d821:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40d828:	48 83 c7 02          	add    rdi,0x2
  40d82c:	45 89 c4             	mov    r12d,r8d
  40d82f:	c5 f8 77             	vzeroupper
  40d832:	eb cf                	jmp    40d803 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x273>
  40d834:	0f 1f 40 00          	nop    DWORD PTR [rax+0x0]
  40d838:	48 83 c7 04          	add    rdi,0x4
  40d83c:	45 89 c4             	mov    r12d,r8d
  40d83f:	c5 f8 77             	vzeroupper
  40d842:	eb bf                	jmp    40d803 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x273>
  40d844:	0f 1f 40 00          	nop    DWORD PTR [rax+0x0]
  40d848:	48 83 c7 06          	add    rdi,0x6
  40d84c:	c5 f8 77             	vzeroupper
  40d84f:	eb b2                	jmp    40d803 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)+0x273>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:
